<!-- refactorlens-action:cdb4ee2aea69cc6a -->
## RefactorLens

`c63469c1` → `HEAD` (868be651)

### Metric changes

| Entity | Verdict | Changed metrics |
|---|---|---|
| `src.pipx.backends.uv:UvBackend` | regressed | NOM 13→17, WMC 41→84 |
| `src.pipx.commands.common:_build_resource_dir_scan` | regressed | CC 4→5, LOC 11→13, NESTING 2→4 |
| `src.pipx.commands.common:_completion_is_exposed` | regressed | CC 4→5 |
| `src.pipx.commands.common:_defer_resource_action` | regressed | PARAMS 1→2 |
| `src.pipx.commands.common:_symlink_package_resource` | regressed | CC 17→18, LOC 50→51 |
| `src.pipx.commands.common:defer_post_install_actions` | regressed | CC 3→7, LOC 13→17, PARAMS 1→2 |
| `src.pipx.commands.common:drop_links_taken_over` | regressed | CC 6→9, LOC 11→13 |
| `src.pipx.commands.common:expose_package_resources` | regressed | LOC 23→24 |
| `src.pipx.commands.common:force_replaces_only` | regressed | CC 2→5, LOC 12→22 |
| `src.pipx.commands.common:get_expected_venv_resource_paths` | regressed | CC 1→8, LOC 2→15, NESTING 0→4 |
| `src.pipx.commands.common:get_exposed_paths_for_package` | regressed | CC 12→17, LOC 25→30 |
| `src.pipx.commands.common:run_post_install_actions` | regressed | LOC 76→84 |
| `src.pipx.commands.inject:_main_spec_with_extras` | regressed | LOC 15→16 |
| `src.pipx.commands.inject:inject` | regressed | CC 10→13, LOC 64→74, PARAMS 5→6, NESTING 2→3 |
| `src.pipx.commands.inject:inject_dep` | regressed | CC 19→25, LOC 69→85, PARAMS 6→8 |
| … 265 more | | |

### New findings (105 in 78 lines)

Not in `c63469c1`:

- `src.pipx.commands.inject:_InjectionBatch._source`: smell `too_many_params`, threshold `PARAMS` (PARAMS 5)
- `src.pipx.venv:Venv._runpip_source_matches`: threshold `CC` (CC 14)
- `src.pipx.venv:Venv`: smell `god_class` (NOM 51→54, WMC 221→258, LCOM4 2→4)
- `src.pipx.backends.uv:UvBackend.install`: smell `long_method`, threshold `CC` (CC 6→17, LOC 34→58)
- `src.pipx.commands.inject:_InjectionBatch._prepare`: smell `long_method`, threshold `CC` (CC 15, LOC 44)
- `src.pipx.commands.install:_handle_existing_install`: smell `long_method`, threshold `CC` (CC 9→11, LOC 55→57)
- `src.pipx.commands.reinstall:_write_reinstall_publication`: smell `long_method`, threshold `CC` (CC 6→11, LOC 19→42)
- `src.pipx.commands.reinstall:resume_reinstall_publication`: smell `long_method` (CC 10→19, LOC 31→42)
- `src.pipx.commands.run:_get_temporary_venv_path`: smell `long_method`, threshold `CC` (CC 9→14, LOC 105→117)
- `src.pipx.commands.upgrade:_upgrade_venv_packages`: smell `long_method`, threshold `CC` (CC 7→19, LOC 40→62)
- `src.pipx.replay_constraints:_stage_replay_dependencies`: smell `long_method`, threshold `CC` (CC 17, LOC 55)
- `src.pipx.replay_provenance:_restore_archive_record`: smell `long_method`, threshold `CC` (CC 19, LOC 45)
- `src.pipx.replay_wheels:_materialize`: smell `long_method`, threshold `CC` (CC 13, LOC 48)
- `src.pipx.replay_wheels:_materialize`: smell `too_many_params`, threshold `PARAMS` (PARAMS 5)
- `src.pipx.venv:Venv._refresh_runpip_records`: smell `long_method`, threshold `CC` (CC 12, LOC 50)
- … and 63 more (see the JSON report)

### Findings moved with the code (1)

The code was renamed or moved and had these findings before. They are not new:

- `src.pipx.venv_inspect:_get_package_dependencies` → `src.pipx.venv_inspect:get_package_dependencies`: threshold `NESTING` (NESTING 4)

### Resolved findings (17 in 12 lines)

- `src.pipx.commands.health:repair`: smell `long_method`, threshold `CC` (CC 12→7, LOC 47→38)
- `src.pipx.commands.reinstall:reinstall`: smell `long_method`, threshold `CC` (CC 10→3, LOC 42→28)
- `src.pipx.commands.upgrade:_upgrade_package`: smell `long_method`, threshold `CC` (CC 10→9, LOC 52→58)
- `src.pipx.package_specifier:translate_pip_args`: smell `long_method` (CC 22→23, LOC 40→39)
- `src.pipx.commands.reinstall:_rebuild_venv`: smell `too_many_params`, threshold `PARAMS` (PARAMS 5→4)
- `src.pipx.commands.reinstall:_reinject_packages`: smell `too_many_params`, threshold `PARAMS` (PARAMS was 5)
- `src.pipx.commands.common:_copy_package_resource`: threshold `CC` (CC 11→3)
- `src.pipx.commands.common:_copy_package_resource`: threshold `NESTING` (NESTING 4→1)
- `src.pipx.commands.manifest:_publish_locks`: threshold `NESTING` (NESTING 4→3)
- `src.pipx.commands.transaction:empty_trash`: threshold `CC` (CC 10→9)
- `src.pipx.interpreter:get_default_python`: threshold `CC` (CC 10→8)
- `src.pipx.venv:Venv._refresh_runpip_injected_records`: threshold `CC` (CC was 11)

### Refactorings detected

- rename Venv._installer_python → Venv.installer_python (0.95)
- rename Venv._runpip_distribution_records → Venv.distribution_records (0.95)
- rename _force_replaces → can_replace_exposed_resource (0.95)
- rename _get_package_dependencies → get_package_dependencies (0.95)
- rename test_lock_manifest_rolls_back_earlier_locks_when_a_target_cannot_be_undone → test_lock_manifest_refuses_directory_target (0.95)
- extract_method Venv._installed_local_source → Venv._installed_source (0.90)
- extract_method _absolute_paths → _absolute_index (0.90)
- extract_method _build_and_expose → _build_install (0.90)
- extract_method _copy_package_resource → publish_copy (0.60)
- extract_method _dfs_package_resources → _dependency_distribution (0.90)
- extract_method _parse_specifier → _absolute_direct_reference (0.60)
- extract_method _rebuild_venv → _reinstall_args (0.60)
- extract_method _remove_resource_named_before_last_dot → _can_remove_resource (0.60)
- extract_method _run_script → _uv_script_path (0.90)
- extract_method changeable_by_others → _path_entries (0.60)
- … and 209 more (see the JSON report)

<sub>Metrics only mean something if the behaviour tests still pass. Generated by RefactorLens without any model call.</sub>
