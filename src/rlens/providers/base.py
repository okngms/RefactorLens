"""LLM sağlayıcı sözleşmesi, hata tipleri ve ortak yeniden deneme mantığı.

Yeni bir sağlayıcı eklemek = `Provider` protokolünü uygulayan ~30 satırlık bir
dosya. Çekirdek ikili bilinçlidir: **Groq** anahtar alıp hemen denemeyi mümkün
kılar, **Ollama** kodun makineden hiç çıkmamasını sağlar.
"""

from __future__ import annotations

import base64
import os
import re
import time
from pathlib import Path
from typing import Protocol, runtime_checkable
from urllib.parse import unquote, unquote_plus

import httpx

from rlens.config import ProviderConfig


class ProviderError(Exception):
    """Sağlayıcı çağrısı kalıcı olarak başarısız olduğunda yükseltilir."""


class ProviderConfigError(ProviderError):
    """Eksik model adı veya API anahtarı gibi yapılandırma sorunları."""


class ProviderRateLimited(ProviderError):
    """Yeniden denemeler tükendi ve sağlayıcı hâlâ oran sınırında (HTTP 429).

    Günlük kotalar dakikalar ya da saatler sürer; etkileşimli komut bekleyemez.
    LensBench bu hatada sıradaki modele geçer (`bench.runner.run_rotation`).
    """


class ProviderUnavailable(ProviderRateLimited):
    """Yeniden denemeler tükendi, sağlayıcı hâlâ geçici olarak hizmet dışı
    (HTTP 503, "high demand") ya da bağlantı kopuyor.

    Oran sınırının alt türüdür çünkü çaresi aynıdır: daha sonra yeniden
    denemek. LensBench bu hatada da sıradaki modele geçer ve yarım kalan birimi
    kaydetmez (ön kayıt N7); modelin yanıtı hakkında bir şey söylemez.
    """


class ProviderRequestTooLarge(ProviderError):
    """İstek sağlayıcının istek başına sınırını aşıyor (HTTP 413, ya da gövdesi
    "Request too large" diyen 429).

    Yeniden denenmez: aynı istek her seferinde aynı boyuttadır. Modelin hatası
    da değildir: bir onarım çağrısı buna takılırsa sonuç `rejected` ya da
    `unstructured` sayılmamalı (LensBench ön kaydı, işletme notu).
    """


class ProviderTimeout(ProviderError):
    """Yeniden denemeler tükendi, istek hâlâ zaman aşımında.

    Modelin hatası değildir; LensBench'te birim `timeout` boşluğu olarak
    kaydedilir (ön kayıt N5).
    """


class ProviderTruncated(ProviderError):
    """Model yanıtı çıktı sınırında kesildi; kısmi metin `partial`'da.

    Sessizce geçseydi yarım bir yanıt modelin hatası gibi görünürdü: `advise`'da
    sözleşme ihlali (`unstructured`), `apply`'da biçimsiz patch. Kesilme bizim
    ayarımızdır (`provider.max_output_tokens`), modelin davranışı değil.
    """

    def __init__(self, message: str, *, partial: str = "") -> None:
        super().__init__(message)
        self.partial = partial


class ProviderEmptyReply(ProviderError):
    """Yanıt geldi ama metni boş: `null`, `""` ya da yalnızca boşluk.

    Okunacak bir şey yoktur; önbelleğe yazılmaz. NVIDIA bir yanıtta
    `content: null` döndürmüştü (2026-11-11, ön kayıt N8).
    """


class ProviderBadResponse(ProviderError):
    """Sunucu yanıt verdi ama sohbet API'sinin biçiminde değil: JSON değil ya da
    beklenen alanlar yok. Çoğunlukla yanlış `provider.base_url` (bir web sayfası
    ya da `/v1` eksik)."""


#: Sağlayıcı tarafında kalan, modelin yanıtı hakkında bir şey söylemeyen
#: hatalar. Onarım çağrılarında yutulmaz: yutulsaydı `rejected` ya da
#: `unstructured` diye modelin hanesine yazılırdı (ön kayıt N5).
PROVIDER_SIDE_ERRORS = (ProviderRequestTooLarge, ProviderRateLimited, ProviderTimeout)


@runtime_checkable
class Provider(Protocol):
    """Tüm sağlayıcıların uyduğu tek metotlu sözleşme."""

    name: str

    def generate(self, system: str, user: str, config: ProviderConfig, temperature: float) -> str:
        """Prompt'u modele gönderir ve ham metin yanıtı döndürür.

        `temperature` ayrı bir parametredir çünkü config'te `advise` bölümüne
        aittir, sağlayıcıya değil: aynı sağlayıcı farklı sıcaklıklarla
        çağrılabilir ve Faz 5 deneyi bunu sabitlemek zorundadır.

        Uygulama kuralları:

        * `config.timeout_seconds` **zorunlu** uygulanır. Zaman aşımı olmayan
          bir çağrı, terminali süresiz kilitleyebilir.
        * Geçici hatalarda `config.max_retries` kadar geri çekilmeli tekrar.
        * Kalıcı hatada `ProviderError`; asla sessizce boş metin dönmez.
        """
        ...


def load_env_file(start: Path | None = None) -> None:
    """`.env` dosyasındaki anahtarları ortama yükler.

    Küçük ve bağımlılıksız: `python-dotenv` eklemek yerine on satır yazmak,
    kurulum yükünü artırmamak için tercih edildi. Zaten tanımlı olan ortam
    değişkenleri **ezilmez** — kabuktan verilen değer dosyadan gelenden
    önceliklidir.
    """
    directory = (start or Path.cwd()).resolve()
    for candidate in [directory, *directory.parents]:
        env_file = candidate / ".env"
        if not env_file.is_file():
            continue
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("\"'")
            if key and key not in os.environ:
                os.environ[key] = value
        return


def scrub(text: str, secrets) -> str:
    """Metindeki gizli değerleri `***` yapar: hata mesajı ve rapor anahtar taşımaz.

    Bazı sunucular hata gövdesinde isteğin başlıklarını geri yansıtır; o gövde
    mesaja kırpılarak girer.
    """
    # Uzun olan önce: biri diğerinin parçasıysa geriye kuyruk kalmasın.
    for secret in sorted(set(secrets), key=len, reverse=True):
        if len(secret) >= 4:
            text = text.replace(secret, "***")
    return text


def safe_url(url: str) -> str:
    """URL'nin gösterilebilir hali: kullanıcı bilgisi ve sorgu `***` olur.

    `urlsplit` kullanılmaz: kodlanmamış `/`, `?` ya da `#` taşıyan bir parolada
    parolanın bir kısmını yol sanar. `@` ana makine bölümünün dışındaysa neyin
    parola olduğu bilinemez ve adresin tamamı gizlenir.
    """
    scheme, separator, rest = url.partition("://")
    if not separator:
        scheme, rest = "", url
    netloc = re.split(r"[/?#]", rest, maxsplit=1)[0]
    tail = rest[len(netloc) :]
    if "@" in tail:
        return f"{scheme}{separator}***"
    userinfo, at, host = netloc.rpartition("@")
    path = re.split(r"[?#]", tail, maxsplit=1)[0]
    hidden = "?***" if len(path) < len(tail) else ""
    return f"{scheme}{separator}{'***@' if at else ''}{host}{path}{hidden}"


def endpoint(base_url: str, path: str) -> str:
    """`base_url`'e API yolunu ekler; sorgu varsa yol sorgudan önce gelir.

    `http://host/v1?a=b` + `/chat/completions` → `http://host/v1/chat/completions?a=b`.
    `#` sonrası atılmaz: httpx onu zaten göndermez, ama kodlanmamış bir parolanın
    parçası olabilir ve `safe_url` adresi gizlemek için onu görmelidir.
    """
    head = re.split(r"[?#]", base_url, maxsplit=1)[0]
    return head.rstrip("/") + path + base_url[len(head) :]


def _rejected(status: int, url: str, headers: dict[str, str], config: ProviderConfig) -> str:
    """401/403 metni: ne gönderildiyse ona göre. Gönderilmemiş anahtar suçlanmaz."""
    if httpx.URL(url).userinfo and "x-goog-api-key" not in headers:
        # httpx adresteki kullanıcı bilgisini `Authorization` olarak gönderir ve
        # varsa Bearer anahtarını ezer; sunucunun gördüğü yalnızca budur.
        return (
            f"The server rejected the user name or password in `provider.base_url` (HTTP "
            f"{status}). Check them; they are sent instead of an API key."
        )
    if config.name == "openai_compatible" and not header_secrets(headers):
        return (
            f"The server refused the request (HTTP {status}) and no API key header was "
            "sent; it probably needs a key. Put the key in an environment variable or a "
            ".env file, and the variable's name (not the key itself) in "
            "`provider.api_key_env` in rlens.yaml."
        )
    if config.name == "ollama":
        # `api_key_env` burada geçersiz bir ayardır; önerilmez.
        return (
            f"The server refused the request (HTTP {status}); `ollama` sends no API key. "
            "Check that `provider.base_url` is the address of your own server and that "
            "nothing in front of it, such as a proxy, asks for a login."
        )
    return (
        f"The provider rejected the API key (HTTP {status}). Check "
        "that the key in your environment or .env file is current and has access "
        "to this model."
    )


def url_secrets(url: str) -> list[str]:
    """URL'deki gizli olabilecek değerler: kullanıcı bilgisi ve sorgu değerleri.

    Sunucu bunları hata gövdesinde geri yansıtabilir. httpx kullanıcı bilgisini
    `Authorization: Basic` başlığına çevirdiği için o biçim de eklenir.
    """
    found = []
    rest = url.partition("://")[2] or url
    userinfo, at, _ = rest.rpartition("@")
    if at:
        user, _, password = userinfo.partition(":")
        found += [userinfo, user, password]
        pair = f"{unquote(user)}:{unquote(password)}"
        found.append(base64.b64encode(pair.encode("utf-8")).decode("ascii"))
    query = rest.partition("?")[2]
    for part in re.split(r"[&;#]", query):
        name, equals, value = part.partition("=")
        found.append(value if equals else name)
    return [*found, *(unquote(item) for item in found), *(unquote_plus(item) for item in found)]


def header_secrets(headers: dict[str, str]) -> list[str]:
    """İstek başlıklarındaki anahtar değerleri (Bearer token, `x-goog-api-key`)."""
    found = []
    for name, value in headers.items():
        lowered = name.lower()
        if lowered == "authorization":
            found.append(value.split(" ", 1)[-1])
        elif "key" in lowered or "token" in lowered:
            found.append(value)
    return found


def require_api_key(variable: str, provider: str) -> str:
    """Ortamdan API anahtarını okur; yoksa ne yapılacağını söyleyerek hata verir."""
    key = os.environ.get(variable, "").strip()
    if not key:
        # Anahtar config'e yazılmaz; `.env.example` kullanıcının projesinde yok.
        raise ProviderConfigError(
            f"{provider} requires an API key. Set {variable} in your environment, or put "
            f"`{variable}=<your key>` in a .env file in your project directory (keys never "
            "go in rlens.yaml). To run without a key, use a local model: "
            "`provider.name: ollama`."
        )
    return key


def require_model(config: ProviderConfig, provider: str) -> str:
    """Model adını config'ten okur; koda gömülmez."""
    if not config.model:
        raise ProviderConfigError(
            f"No model configured for {provider}. Set `provider.model` in rlens.yaml in "
            "your project root (create the file if there is none):\n\n"
            f"  provider:\n    name: {config.name}\n    model: <a model name from {provider}>\n\n"
            "Model names change often, so rlens does not hard-code one."
        )
    return config.model


#: Yeniden denemeye değer HTTP durum kodları: oran limiti ve sunucu hataları.
RETRYABLE_STATUS = frozenset({408, 409, 425, 429, 500, 502, 503, 504})

#: 503 ("high demand") ve kopan bağlantı için en çok bu kadar yeniden deneme; `max_retries`'tan
#: bağımsız. Yoğunluk saniyeler içinde geçmiyor ve reddedilen istekler günlük
#: kotadan düşüyor olabilir: 2026-10-21'de üç 503 dalgası × 7 deneme Gemini'nin
#: günlük 20 isteğini tek birim bitmeden tüketti (ön kayıt N7).
MAX_UNAVAILABLE_RETRIES = 1

#: Sunucunun önerdiği bekleme süresine eklenen pay.
#:
#: "5.04 saniye sonra dene" denildiğinde tam 5.04 beklemek sınıra sıfır payla
#: dönmek demektir; sayaç tarafındaki en ufak kayma ikinci bir 429 üretir.
RETRY_MARGIN_SECONDS = 1.0

#: Sunucu saçma bir süre önerirse beklenecek üst sınır.
MAX_RETRY_WAIT_SECONDS = 60.0

#: Gövdedeki bekleme önerisi: Groq "Please try again in 5.04s", Gemini
#: "Please retry in 12.3s" ve `RetryInfo` ayrıntısında `"retryDelay": "12s"`.
_RETRY_HINT = re.compile(
    r"(?:try again|retry) in ([0-9]+(?:\.[0-9]+)?)\s*s"
    r'|"retryDelay":\s*"([0-9]+(?:\.[0-9]+)?)s"',
    re.IGNORECASE,
)

#: 429 gövdesinde istek başına sınır işareti. Groq dakikalık token sınırını tek
#: istek aştığında 413 değil 429 döndürür ("Request too large ... Limit 1000,
#: Requested 1069"); beklemek bunu çözmez, aynı istek yine aynı boyuttadır.
_TOO_LARGE_HINT = re.compile(r"request too large", re.IGNORECASE)


def advised_wait(response) -> float | None:
    """Sunucunun önerdiği bekleme süresi, saniye.

    İki kaynağa bakılır: standart `Retry-After` başlığı ve gövdedeki serbest
    metin. Groq oran limitinde ikincisini kullanır ve saniyenin yüzdeliğine
    kadar söyler — üstel geri çekilme bunu tahmin etmeye çalışmak zorunda
    değildir, okumak yeterlidir.

    Eksik başlık ya da gövde bir hata değildir: her sağlayıcı öneride bulunmaz
    ve bulunmadığında üstel geri çekilmeye dönülür.
    """
    headers = getattr(response, "headers", None) or {}
    header = headers.get("retry-after") or headers.get("Retry-After")
    if header:
        try:
            return float(header)
        except ValueError:
            pass  # HTTP-date biçimi; gövdeye düşülür

    body = getattr(response, "text", "") or ""
    match = _RETRY_HINT.search(body)
    return float(match.group(1) or match.group(2)) if match else None


def backoff_delay(attempt: int, response=None) -> float:
    """Bir sonraki denemeye kadar beklenecek süre.

    Üstel geri çekilme bir tahmindir; sunucu gerçek süreyi biliyorsa onunkine
    uyulur. İkisinin **büyüğü** alınır: sunucu 0.5 saniye derken 4 saniye
    beklemek zararsızdır, tersi ikinci bir 429'dur.
    """
    exponential = float(2**attempt)
    advised = advised_wait(response) if response is not None else None
    if advised is None:
        return exponential
    return min(max(exponential, advised + RETRY_MARGIN_SECONDS), MAX_RETRY_WAIT_SECONDS)


def post_with_retry(
    url: str,
    payload: dict,
    headers: dict[str, str],
    config: ProviderConfig,
    *,
    sleep=time.sleep,
) -> dict:
    """Geri çekilmeli POST.

    Ücretsiz katmanlarda oran limiti kuraldır, istisna değil. Geri çekilme
    üstel olur (1s, 2s, 4s…) çünkü sabit aralıkla ısrar etmek limiti daha da
    kötüleştirir — **ama sunucu gerçek süreyi söylüyorsa ona uyulur.**

    Bu fark ölçüldü: 5a'nın ilk koşusunda 36 çağrının 8'i 429 ile düştü ve
    hepsi en uzun prompt'lu hedefteydi. Groq "13.9 saniye sonra dene" diyordu,
    üstel geri çekilme 4 saniye bekliyordu. Kayıp rastgele değildi: uzun
    prompt'lu koşullar daha çok kaybediyordu, yani A/B karşılaştırması
    müdahaleye değil hangi çağrının hayatta kaldığına bakar hâle gelmişti.

    `sleep` dışarıdan verilebilir; testler gerçekten beklemek zorunda kalmasın
    diye.
    """
    last_error: Exception | None = None
    unavailable = 0
    # `base_url` ayrıca taranır: kodlanmamış `?` ya da `#` içeren bir parola, araya
    # yol girince farklı parçalanır ve sunucunun yansıttığı değerle eşleşmez.
    secrets = [*header_secrets(headers), *url_secrets(url), *url_secrets(config.base_url or "")]
    shown = safe_url(url)

    def said(response) -> str:
        """Sunucunun söylediğinin kısa, anahtarsız hali.

        Önce silinir, sonra kırpılır: tersi sırada 300. karakterde bölünen
        anahtarın başı eşleşmez ve mesaja sızar.
        """
        return scrub(response.text or "", secrets)[:300]

    def why(exc) -> str:
        return scrub(str(exc).replace(url, shown), secrets)

    for attempt in range(config.max_retries + 1):
        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=config.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            last_error = exc
            if attempt < config.max_retries:
                sleep(backoff_delay(attempt))
                continue
            raise ProviderTimeout(
                f"The request timed out after {config.timeout_seconds}s "
                f"({config.max_retries + 1} attempts). The model may be slow or the server "
                "busy: raise `provider.timeout_seconds` in rlens.yaml, try again later, or "
                "use a smaller model."
            ) from exc
        except (httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            # Bağlantı koptu ya da sıfırlandı (2026-10-24, WinError 10054): 503 gibi
            # geçicidir ve modelin hatası değildir; aynı sınırla yeniden denenir.
            last_error = exc
            unavailable += 1
            if unavailable > MAX_UNAVAILABLE_RETRIES:
                raise ProviderUnavailable(
                    f"Could not reach {shown} (the connection failed twice: "
                    f"{why(exc)}). Check `provider.base_url` and that the "
                    "server is running, then try again."
                ) from exc
            sleep(backoff_delay(attempt))
            continue
        except httpx.InvalidURL as exc:
            # `HTTPError` alt türü değildir. Metni eklenmez: "Invalid port: ..."
            # kodlanmamış bir parolanın parçasını taşıyabilir.
            raise ProviderConfigError(
                f"`provider.base_url` is not a valid address ({shown}). Check the host and "
                "port; special characters in a user name or password must be "
                "percent-encoded."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Could not send the request to {shown}: {why(exc)}. Check `provider.base_url`."
            ) from exc

        if response.status_code == 413 or (
            response.status_code == 429 and _TOO_LARGE_HINT.search(response.text or "")
        ):
            raise ProviderRequestTooLarge(
                f"The provider refused the request as too large (HTTP "
                f"{response.status_code}). Lower `advise.max_context_tokens` or use a model "
                f"with a larger limit. Provider said: {said(response)}"
            )
        if response.status_code == 503:
            unavailable += 1
            if unavailable > MAX_UNAVAILABLE_RETRIES:
                raise ProviderUnavailable(_unavailable(said(response)))
        if response.status_code in RETRYABLE_STATUS and attempt < config.max_retries:
            sleep(backoff_delay(attempt, response))
            continue

        if response.status_code in (401, 403):
            raise ProviderError(_rejected(response.status_code, url, headers, config))
        if response.status_code == 404:
            raise ProviderError(
                f"Endpoint or model not found ({shown}). Check `provider.model` "
                f"and `provider.base_url`."
            )
        if response.status_code == 503:
            raise ProviderUnavailable(_unavailable(said(response)))
        if response.status_code == 429:
            raise ProviderRateLimited(
                f"The provider's rate limit or quota was reached (HTTP 429) and "
                f"{config.max_retries} retries did not help. Wait and run again (targets "
                "that finished are cached), or use another model. Provider said: "
                f"{said(response)}"
            )
        if response.status_code >= 400:
            raise ProviderError(
                f"The provider returned HTTP {response.status_code}. Provider said: "
                f"{said(response)}"
            )

        try:
            return response.json()
        except ValueError as exc:
            headers = getattr(response, "headers", None) or {}
            kind = scrub(headers.get("content-type") or "no content type", secrets)
            raise ProviderBadResponse(
                f"The server at {shown} answered HTTP {response.status_code} with something "
                f"that is not JSON ({kind}). Check `provider.base_url`: it should be the "
                "API root (for OpenAI-compatible servers it usually ends in /v1), not a "
                "web page."
            ) from exc

    # Buraya yalnızca bağlantı hatasıyla düşülür (`max_retries` bağlantı
    # sınırından küçükse döngü önce biter).
    raise ProviderUnavailable(
        f"Could not reach {shown} ({why(last_error)}). Check "
        "`provider.base_url` and that the server is running, then try again."
    )


def _unavailable(said: str) -> str:
    return (
        "The provider is temporarily unavailable (HTTP 503) and a retry did not help. "
        f"Try again in a few minutes, or use another model. Provider said: {said}"
    )
