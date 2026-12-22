"""LLM sağlayıcı sözleşmesi, hata tipleri ve ortak yeniden deneme mantığı.

Yeni bir sağlayıcı eklemek = `Provider` protokolünü uygulayan ~30 satırlık bir
dosya. Çekirdek ikili bilinçlidir: **Groq** anahtar alıp hemen denemeyi mümkün
kılar, **Ollama** kodun makineden hiç çıkmamasını sağlar.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Protocol, runtime_checkable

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
                f"Request timed out after {config.timeout_seconds}s "
                f"({config.max_retries + 1} attempts)."
            ) from exc
        except (httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            # Bağlantı koptu ya da sıfırlandı (2026-10-24, WinError 10054): 503 gibi
            # geçicidir ve modelin hatası değildir; aynı sınırla yeniden denenir.
            last_error = exc
            unavailable += 1
            if unavailable > MAX_UNAVAILABLE_RETRIES:
                raise ProviderUnavailable(f"Network error after retries: {exc}") from exc
            sleep(backoff_delay(attempt))
            continue
        except httpx.HTTPError as exc:
            raise ProviderError(f"Network error: {exc}") from exc

        if response.status_code == 413 or (
            response.status_code == 429 and _TOO_LARGE_HINT.search(response.text or "")
        ):
            raise ProviderRequestTooLarge(
                f"Provider returned HTTP {response.status_code} (request too large): "
                f"{response.text[:300]}"
            )
        if response.status_code == 503:
            unavailable += 1
            if unavailable > MAX_UNAVAILABLE_RETRIES:
                raise ProviderUnavailable(
                    f"Provider returned HTTP 503 (unavailable) after retries: {response.text[:300]}"
                )
        if response.status_code in RETRYABLE_STATUS and attempt < config.max_retries:
            sleep(backoff_delay(attempt, response))
            continue

        if response.status_code == 401:
            raise ProviderError("Authentication failed. Check your API key.")
        if response.status_code == 404:
            raise ProviderError(
                f"Endpoint or model not found ({url}). Check `provider.model` "
                f"and `provider.base_url`."
            )
        if response.status_code == 503:
            raise ProviderUnavailable(
                f"Provider returned HTTP 503 (unavailable) after retries: {response.text[:300]}"
            )
        if response.status_code == 429:
            raise ProviderRateLimited(
                f"Provider returned HTTP 429 (rate limit) after retries: {response.text[:300]}"
            )
        if response.status_code >= 400:
            raise ProviderError(
                f"Provider returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError("Provider returned a non-JSON response.") from exc

    raise ProviderError(f"Request failed after retries: {last_error}")
