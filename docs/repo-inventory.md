# Repository inventory

This report contains repository structure and metadata only. Sensitive filename hits are never opened.

## Scan metadata

- Inventory version: `found-000-v1`
- Generated at (UTC): `2026-11-10T13:25:46+00:00`
- Source fingerprint: `sha256:c8b31379229fee99b7c5153e5800d47cc2abca18e794d2b0a15b7fc06adf3eaa`
- Repository root: `D:/akagent`
- Scanned files: `2246`
- Secret contents read: `false`
- Freshness limit: `24 hours`

## Git status and branch

- Availability: `git worktree`
- Branch: `master`
- HEAD: `e9a37bf32dc29b9e7989489949374abc646bfc2f`

## Top-level directories

| Directory | Scanned files |
|---|---:|
| `.ci-artifacts/` | 3 |
| `.github/` | 1 |
| `.openai/` | 0 |
| `adapters/` | 22 |
| `apps/` | 133 |
| `ci/` | 1 |
| `deploy/` | 8 |
| `docs/` | 573 |
| `infra/` | 34 |
| `integrations/` | 9 |
| `modules/` | 319 |
| `orchestration/` | 24 |
| `packages/` | 557 |
| `scripts/` | 50 |
| `tests/` | 496 |

## Existing applications and modules

| Path | Files | Runtime source files |
|---|---:|---:|
| `adapters/contract` | 1 | 0 |
| `adapters/douyin` | 3 | 3 |
| `adapters/fake` | 3 | 2 |
| `adapters/manual` | 1 | 0 |
| `adapters/platform_browser` | 9 | 8 |
| `adapters/xiaohongshu` | 5 | 5 |
| `apps/__init__.py` | 1 | 1 |
| `apps/api` | 10 | 7 |
| `apps/knowledge-site` | 11 | 5 |
| `apps/media_backup.py` | 1 | 1 |
| `apps/media_workspace.py` | 1 | 1 |
| `apps/scheduler` | 5 | 4 |
| `apps/web-console` | 98 | 52 |
| `apps/worker` | 5 | 4 |
| `apps/workspace_services.py` | 1 | 1 |
| `infra/__init__.py` | 1 | 1 |
| `infra/compose` | 3 | 0 |
| `infra/foundation` | 24 | 23 |
| `infra/policies` | 5 | 4 |
| `infra/scripts` | 1 | 0 |
| `modules/agent` | 10 | 10 |
| `modules/analytics` | 12 | 6 |
| `modules/approval` | 2 | 2 |
| `modules/audit` | 13 | 7 |
| `modules/canonical_content` | 10 | 4 |
| `modules/content_studio` | 31 | 28 |
| `modules/distribution` | 25 | 19 |
| `modules/feedback` | 18 | 12 |
| `modules/geo_content` | 11 | 5 |
| `modules/geo_region` | 9 | 3 |
| `modules/governance` | 6 | 0 |
| `modules/iam` | 15 | 8 |
| `modules/knowledge` | 10 | 4 |
| `modules/media` | 22 | 16 |
| `modules/model_gateway` | 11 | 5 |
| `modules/operations` | 13 | 13 |
| `modules/platforms` | 5 | 5 |
| `modules/policy` | 9 | 3 |
| `modules/production` | 13 | 7 |
| `modules/provenance` | 13 | 7 |
| `modules/qa` | 12 | 6 |
| `modules/support` | 19 | 13 |
| `modules/topic` | 21 | 15 |
| `modules/workflow` | 9 | 3 |
| `packages/contracts` | 403 | 13 |
| `packages/db` | 141 | 127 |
| `packages/local_state` | 5 | 4 |
| `packages/observability` | 3 | 2 |
| `packages/prompt_registry` | 3 | 2 |
| `packages/testkit` | 2 | 1 |

## Dependency manifests

- `apps/knowledge-site/package.json`
- `apps/knowledge-site/pnpm-lock.yaml`
- `apps/web-console/package.json`
- `apps/web-console/pnpm-lock.yaml`
- `docs/external-dependencies.yaml`
- `pyproject.toml`
- `requirements-browser.txt`
- `requirements-postgres.txt`
- `requirements-storage.txt`
- `requirements.txt`

## Migrations

- `alembic.ini`
- `packages/db/migrations/__init__.py`
- `packages/db/migrations/env.py`
- `packages/db/migrations/planned/README.md`
- `packages/db/migrations/script.py.mako`
- `packages/db/migrations/versions/20260915_gov_001_governance_scope.sql`
- `packages/db/migrations/versions/20260915_gov_002_release_levels.sql`
- `packages/db/migrations/versions/20260915_gov_003_raci_policy.sql`
- `packages/db/migrations/versions/20260915_gov_004_risk_policy.sql`
- `packages/db/migrations/versions/20260915_gov_005_policy_card.sql`
- `packages/db/migrations/versions/20260915_gov_006_tech_stack_baseline.sql`
- `packages/db/migrations/versions/20260916_found_000_repository_inventory.sql`
- `packages/db/migrations/versions/20260916_found_001_repository_baseline.sql`
- `packages/db/migrations/versions/20260916_found_002_runtime_entry_baseline.sql`
- `packages/db/migrations/versions/20260916_found_003a_database_baseline.sql`
- `packages/db/migrations/versions/20260916_found_003b_storage_baseline.sql`
- `packages/db/migrations/versions/20260916_found_003d_task_jobs.sql`
- `packages/db/migrations/versions/20260916_found_004a_migration_baseline.py`
- `packages/db/migrations/versions/20260916_found_004b_outbox.py`
- `packages/db/migrations/versions/20260916_found_004c_task_leases.py`
- `packages/db/migrations/versions/20260916_found_004d_failure_retry.py`
- `packages/db/migrations/versions/20260916_found_004e_replay.py`
- `packages/db/migrations/versions/20260916_found_004f_api_observability.py`
- `packages/db/migrations/versions/20260916_found_006a_health_metrics.py`
- `packages/db/migrations/versions/20260916_found_006b_tracing_cost.py`
- `packages/db/migrations/versions/20260916_found_007a_openapi.py`
- `packages/db/migrations/versions/20260916_found_007b_events.py`
- `packages/db/migrations/versions/20260916_found_007c_agent_output.py`
- `packages/db/migrations/versions/20260916_found_007d_core_contracts.py`
- `packages/db/migrations/versions/20260918_account_core_001.py`
- `packages/db/migrations/versions/20260918_agent_core_001.py`
- `packages/db/migrations/versions/20260918_agent_core_002.py`
- `packages/db/migrations/versions/20260918_agent_core_003.py`
- `packages/db/migrations/versions/20260918_agent_core_004.py`
- `packages/db/migrations/versions/20260918_canon_001.py`
- `packages/db/migrations/versions/20260918_canon_002.py`
- `packages/db/migrations/versions/20260918_canon_003.py`
- `packages/db/migrations/versions/20260918_canon_004.py`
- `packages/db/migrations/versions/20260918_canon_005.py`
- `packages/db/migrations/versions/20260918_feedback_core_001.py`
- `packages/db/migrations/versions/20260918_found_003c_redis.py`
- `packages/db/migrations/versions/20260918_found_008_control_plane.py`
- `packages/db/migrations/versions/20260918_found_009_testkit.py`
- `packages/db/migrations/versions/20260918_found_010_platform_contracts.py`
- `packages/db/migrations/versions/20260918_found_011_architecture_guard.py`
- `packages/db/migrations/versions/20260918_found_012a_ci.py`
- `packages/db/migrations/versions/20260918_found_012b_supply_chain.py`
- `packages/db/migrations/versions/20260918_found_013_registry.py`
- `packages/db/migrations/versions/20260918_geo_region_core_001.py`
- `packages/db/migrations/versions/20260918_gov_007_data_processing_policy.py`
- `packages/db/migrations/versions/20260918_gov_008_operational_targets.py`
- `packages/db/migrations/versions/20260918_gov_009_account_dependency.py`
- `packages/db/migrations/versions/20260918_gov_010_vendor_inventory.py`
- `packages/db/migrations/versions/20260918_iam_core_001.py`
- `packages/db/migrations/versions/20260918_know_001.py`
- `packages/db/migrations/versions/20260918_know_002.py`
- `packages/db/migrations/versions/20260918_model_core_001.py`
- `packages/db/migrations/versions/20260918_model_core_002.py`
- `packages/db/migrations/versions/20260918_obs_core_001.py`
- `packages/db/migrations/versions/20260918_obs_core_002.py`
- `packages/db/migrations/versions/20260918_obs_core_003.py`
- `packages/db/migrations/versions/20260918_prov_001.py`
- `packages/db/migrations/versions/20260918_prov_002.py`
- `packages/db/migrations/versions/20260918_prov_003.py`
- `packages/db/migrations/versions/20260918_sched_001.py`
- `packages/db/migrations/versions/20260918_topic_001.py`
- `packages/db/migrations/versions/20260918_topic_002.py`
- `packages/db/migrations/versions/20260918_topic_003.py`
- `packages/db/migrations/versions/20260918_topic_004.py`
- `packages/db/migrations/versions/20260918_topic_005.py`
- `packages/db/migrations/versions/20260918_topic_006.py`
- `packages/db/migrations/versions/20260918_topic_007.py`
- `packages/db/migrations/versions/20260918_topic_008.py`
- `packages/db/migrations/versions/20260918_workflow_core_001.py`
- `packages/db/migrations/versions/20260918_workflow_core_002.py`
- `packages/db/migrations/versions/20260918_workflow_core_003.py`
- `packages/db/migrations/versions/20260919_agent_core_005a.py`
- `packages/db/migrations/versions/20260919_agent_core_005b.py`
- `packages/db/migrations/versions/20260919_agent_core_005c.py`
- `packages/db/migrations/versions/20260919_agent_core_005d.py`
- `packages/db/migrations/versions/20260919_agent_core_005e.py`
- `packages/db/migrations/versions/20260919_approval_001.py`
- `packages/db/migrations/versions/20260919_approval_002.py`
- `packages/db/migrations/versions/20260919_canon_006.py`
- `packages/db/migrations/versions/20260919_dist_001.py`
- `packages/db/migrations/versions/20260919_dist_002.py`
- `packages/db/migrations/versions/20260919_dist_003a.py`
- `packages/db/migrations/versions/20260919_dist_003b.py`
- `packages/db/migrations/versions/20260919_dist_004.py`
- `packages/db/migrations/versions/20260919_dist_005a.py`
- `packages/db/migrations/versions/20260919_dist_005b.py`
- `packages/db/migrations/versions/20260919_dist_006a.py`
- `packages/db/migrations/versions/20260919_dist_006b.py`
- `packages/db/migrations/versions/20260919_dist_006c.py`
- `packages/db/migrations/versions/20260919_dist_007.py`
- `packages/db/migrations/versions/20260919_dist_008a.py`
- `packages/db/migrations/versions/20260919_dist_008b.py`
- `packages/db/migrations/versions/20260919_dist_009.py`
- `packages/db/migrations/versions/20260919_dist_010.py`
- `packages/db/migrations/versions/20260919_dist_011.py`
- `packages/db/migrations/versions/20260919_eval_001.py`
- `packages/db/migrations/versions/20260919_feedback_core_002.py`
- `packages/db/migrations/versions/20260919_geo_content_001.py`
- `packages/db/migrations/versions/20260919_geo_content_002.py`
- `packages/db/migrations/versions/20260919_model_001.py`
- `packages/db/migrations/versions/20260919_model_003.py`
- `packages/db/migrations/versions/20260919_policy_001.py`
- `packages/db/migrations/versions/20260919_policy_002.py`
- `packages/db/migrations/versions/20260919_prod_001.py`
- `packages/db/migrations/versions/20260919_prod_002.py`
- `packages/db/migrations/versions/20260919_prod_003.py`
- `packages/db/migrations/versions/20260919_prod_004.py`
- `packages/db/migrations/versions/20260919_qa_001.py`
- `packages/db/migrations/versions/20260919_qa_002.py`
- `packages/db/migrations/versions/20260919_qa_003.py`
- `packages/db/migrations/versions/20260919_site_001.py`
- `packages/db/migrations/versions/20260919_site_002.py`
- `packages/db/migrations/versions/20260919_site_003.py`
- `packages/db/migrations/versions/20260920_analytics_001.py`
- `packages/db/migrations/versions/20260920_analytics_002.py`
- `packages/db/migrations/versions/20260920_analytics_003.py`
- `packages/db/migrations/versions/20260920_geo_content_003.py`
- `packages/db/migrations/versions/20260920_geo_region_001.py`
- `packages/db/migrations/versions/20260920_geo_region_002.py`
- `packages/db/migrations/versions/20260920_media_001.py`
- `packages/db/migrations/versions/20260920_media_002.py`
- `packages/db/migrations/versions/20260920_media_003a.py`
- `packages/db/migrations/versions/20260920_media_003b.py`
- `packages/db/migrations/versions/20260920_media_003c.py`
- `packages/db/migrations/versions/20260920_media_004a.py`
- `packages/db/migrations/versions/20260920_media_004b.py`
- `packages/db/migrations/versions/20260920_media_005a.py`
- `packages/db/migrations/versions/20260920_media_005b.py`
- `packages/db/migrations/versions/20260920_media_006.py`
- `packages/db/migrations/versions/20260920_site_004.py`
- `packages/db/migrations/versions/20260921_analytics_004.py`
- `packages/db/migrations/versions/20260921_feedback_core_003.py`
- `packages/db/migrations/versions/20260921_feedback_core_004.py`
- `packages/db/migrations/versions/20260921_feedback_core_005.py`
- `packages/db/migrations/versions/20260921_feedback_exp_001.py`
- `packages/db/migrations/versions/20260921_sup_001.py`
- `packages/db/migrations/versions/20260921_sup_002.py`

## Environment variable names

| Name | Referenced by |
|---|---|
| `AKAGENT_DOCKER_EXECUTABLE` | `modules/qa/container_runner.py` |
| `AKAGENT_EXPERIMENT_IMAGE_REF` | `modules/qa/container_runner.py` |
| `AKAGENT_EXPERIMENT_RUNNER_PROFILE` | `modules/qa/container_runner.py` |
| `API_PORT` | `apps/api/__main__.py`, `apps/api/main.py` |
| `DATABASE_URL` | `packages/db/migrations/env.py` |
| `DEMO_API_KEY` | `tests/contract/test_found_000_inventory.py` |
| `FFMPEG_EXECUTABLE` | `modules/content_studio/audio.py`, `modules/content_studio/video.py`, `scripts/render-motion-video.py` |
| `FFPROBE_EXECUTABLE` | `modules/content_studio/video_qa.py` |
| `FORCE_JSON_SCHEMA_REGEN` | `scripts/generate_json_schemas.py` |
| `ITERATIONS` | `modules/iam/infrastructure/console_auth.py` |
| `MINIO_ROOT_PASSWORD` | `infra/compose/storage.dev.yaml` |
| `MINIO_ROOT_USER` | `infra/compose/storage.dev.yaml` |
| `MODEL_BASE_URL` | `integrations/langchain/responses.py`, `modules/model_gateway/console_provider.py` |
| `MODEL_CONTENT_ID` | `modules/model_gateway/console_provider.py` |
| `MODEL_ID` | `modules/model_gateway/console_provider.py` |
| `MODEL_PROVIDER` | `integrations/langchain/responses.py`, `modules/model_gateway/console_provider.py` |
| `MODEL_TIMEOUT_SECONDS` | `modules/model_gateway/console_provider.py` |
| `OPENAI_API_KEY` | `integrations/langchain/responses.py`, `modules/model_gateway/console_provider.py` |
| `OPENAI_MODEL` | `modules/model_gateway/console_provider.py` |
| `WORKFLOW_API_BASE` | `apps/api/main.py` |
| `WORKFLOW_AUTH_REQUIRED` | `modules/operations/runtime.py` |
| `WORKFLOW_BROWSER_WORKER_ID` | `modules/operations/runtime.py` |
| `XHS_ALLOW_EXPERIMENTAL_REPLY` | `apps/api/main.py` |

## Sensitive filename hits

| Path | Redacted type | Size |
|---|---|---:|
| `apps/web-console/src/assets/design-tokens.css` | `credential-name-marker` | 3113 |
| `packages/contracts/jsonschema/token-lease.schema.json` | `credential-name-marker` | 1148 |
| `scripts/check_secrets.py` | `credential-name-marker` | 1894 |
| `tests/integration/test_design_tokens_ui.py` | `credential-name-marker` | 6544 |

## Deployment scripts

- `.github/workflows/ci.yml`
- `deploy/environments/dev/README.md`
- `deploy/environments/dev/database.env.example`
- `deploy/environments/dev/storage.env.example`
- `deploy/environments/dev/task-queue.env.example`
- `deploy/environments/staging/README.md`
- `deploy/environments/staging/database.env.example`
- `deploy/environments/staging/storage.env.example`
- `deploy/environments/staging/task-queue.env.example`
- `scripts/bootstrap_foundation_db.py`
- `scripts/restart-web-console.ps1`
- `scripts/start-web-console.ps1`
- `scripts/start-workflow-production.ps1`
- `scripts/start-workflow.ps1`
- `scripts/start-xhs-login.ps1`
- `scripts/start-xhs-login.py`

## Test entrypoints

Recommended repository gate: `python -m pytest tests --maxfail=1 -q`

- `scripts/check_architecture.py`
- `scripts/check_ci_configuration.py`
- `scripts/check_event_compatibility.py`
- `scripts/check_foundation_contracts.py`
- `scripts/check_json_schemas.py`
- `scripts/check_langgraph_task_registry.py`
- `scripts/check_lockfiles.py`
- `scripts/check_migrations.py`
- `scripts/check_openapi_compatibility.py`
- `scripts/check_openapi_contract.py`
- `scripts/check_plan_consistency.py`
- `scripts/check_secrets.py`
- `scripts/check_supply_chain.py`
- `scripts/check_task_card_precision.py`
- `scripts/check_task_card_registry_refs.py`
- `scripts/check_v3_completion_evidence.py`
- `scripts/check_workspace_visuals.py`
- `tests/accessibility/test_site_004.py`
- `tests/contract/test_analytics_001_contract.py`
- `tests/contract/test_analytics_002_contract.py`
- `tests/contract/test_analytics_003_contract.py`
- `tests/contract/test_analytics_004_contract.py`
- `tests/contract/test_completed_task_evidence.py`
- `tests/contract/test_feedback_core_003_contract.py`
- `tests/contract/test_feedback_core_004_contract.py`
- `tests/contract/test_feedback_core_005_contract.py`
- `tests/contract/test_feedback_exp_001_contract.py`
- `tests/contract/test_feedback_live_contract.py`
- `tests/contract/test_found_000_inventory.py`
- `tests/contract/test_found_001_repository_baseline.py`
- `tests/contract/test_found_002_runtime_entries.py`
- `tests/contract/test_found_003a_database.py`
- `tests/contract/test_found_003b_key_policy.py`
- `tests/contract/test_found_003b_storage.py`
- `tests/contract/test_found_003c_redis.py`
- `tests/contract/test_found_003d_task_jobs.py`
- `tests/contract/test_found_004a_migrations.py`
- `tests/contract/test_found_004b_outbox.py`
- `tests/contract/test_found_004c_task_claim.py`
- `tests/contract/test_found_004d_failure_retry.py`
- `tests/contract/test_found_004e_replay.py`
- `tests/contract/test_found_005_observability.py`
- `tests/contract/test_found_006a_metrics.py`
- `tests/contract/test_found_006b_tracing_cost.py`
- `tests/contract/test_found_007a_constraint_regressions.py`
- `tests/contract/test_found_007a_openapi.py`
- `tests/contract/test_found_007b_envelope_regressions.py`
- `tests/contract/test_found_007b_events.py`
- `tests/contract/test_found_007b_versioned_consumers.py`
- `tests/contract/test_found_007c_agent_output.py`
- `tests/contract/test_found_007d_approval_schema.py`
- `tests/contract/test_found_007d_core_schemas.py`
- `tests/contract/test_found_007d_cross_fields.py`
- `tests/contract/test_found_007d_gate.py`
- `tests/contract/test_found_007d_observation_binding.py`
- `tests/contract/test_found_008_control_plane.py`
- `tests/contract/test_found_009_testkit_contract.py`
- `tests/contract/test_found_010_platform_contracts.py`
- `tests/contract/test_found_011_architecture_guard.py`
- `tests/contract/test_found_012a_ci.py`
- `tests/contract/test_found_012b_supply_chain.py`
- `tests/contract/test_found_013_registry.py`
- `tests/contract/test_geo_content_002_contract.py`
- `tests/contract/test_geo_content_003_contract.py`
- `tests/contract/test_geo_region_001_contract.py`
- `tests/contract/test_geo_region_002_contract.py`
- `tests/contract/test_geo_region_002_migration_contract.py`
- `tests/contract/test_gov_001_migration.py`
- `tests/contract/test_gov_001_scope.py`
- `tests/contract/test_gov_002_release_levels.py`
- `tests/contract/test_gov_003_raci.py`
- `tests/contract/test_gov_004_risk_policy.py`
- `tests/contract/test_gov_005_policy_card.py`
- `tests/contract/test_gov_006_tech_stack.py`
- `tests/contract/test_gov_007_data_processing.py`
- `tests/contract/test_gov_008_operational_targets.py`
- `tests/contract/test_gov_009_account_dependency.py`
- `tests/contract/test_gov_010_vendor_inventory.py`
- `tests/contract/test_media_001_contract.py`
- `tests/contract/test_media_002_contract.py`
- `tests/contract/test_media_003a_contract.py`
- `tests/contract/test_media_003b_contract.py`
- `tests/contract/test_media_003c_contract.py`
- `tests/contract/test_media_003c_postgres_sql.py`
- `tests/contract/test_media_004a_contract.py`
- `tests/contract/test_media_004a_postgres_sql.py`
- `tests/contract/test_media_004b_contract.py`
- `tests/contract/test_media_005a_contract.py`
- `tests/contract/test_media_005b_contract.py`
- `tests/contract/test_media_006_contract.py`
- `tests/contract/test_oauth_contracts.py`
- `tests/contract/test_site_004_contract.py`
- `tests/contract/test_support_contracts.py`
- `tests/contract/test_v3_completion_evidence.py`
- `tests/contract/test_v3_task_precision.py`
- `tests/contract/test_workspace_shared_boundaries.py`
- `tests/integration/conftest.py`
- `tests/integration/test_account_connection_models.py`
- `tests/integration/test_account_health_api.py`
- `tests/integration/test_account_health_ui.py`
- `tests/integration/test_account_management_api.py`
- `tests/integration/test_account_matrix.py`
- `tests/integration/test_agent_core_005b_research.py`
- `tests/integration/test_agent_core_005c_rights_provenance.py`
- `tests/integration/test_agent_core_005d_transform.py`
- `tests/integration/test_agent_core_005e_qa.py`
- `tests/integration/test_analytics_001_migration.py`
- `tests/integration/test_analytics_002_migration.py`
- `tests/integration/test_analytics_003_migration.py`
- `tests/integration/test_analytics_004_migration.py`
- `tests/integration/test_audit_persistence.py`
- `tests/integration/test_bilingual_motion_canvas.py`
- `tests/integration/test_browser_capabilities_api.py`
- `tests/integration/test_browser_capability_panel.py`
- `tests/integration/test_browser_job_binding.py`
- `tests/integration/test_browser_recovery_api.py`
- `tests/integration/test_browser_recovery_ui.py`
- `tests/integration/test_browser_scheduling_api.py`
- `tests/integration/test_browser_scheduling_ui.py`
- `tests/integration/test_browser_scheduling_worker_signals.py`
- `tests/integration/test_browser_stop_boundaries.py`
- `tests/integration/test_browser_visibility_controls.py`
- `tests/integration/test_business_backup_api.py`
- `tests/integration/test_business_backup_ui.py`
- `tests/integration/test_canonical_content_api.py`
- `tests/integration/test_collaboration.py`
- `tests/integration/test_column_performance_api.py`
- `tests/integration/test_column_performance_ui.py`
- `tests/integration/test_console_api_recovery.py`
- `tests/integration/test_console_auth_api.py`
- `tests/integration/test_console_auth_ui.py`
- `tests/integration/test_console_startup.py`
- `tests/integration/test_content_costs_ui.py`
- `tests/integration/test_content_editorial_rewrite.py`
- `tests/integration/test_content_image_import_ui.py`
- `tests/integration/test_content_performance_api.py`
- `tests/integration/test_content_performance_ui.py`
- `tests/integration/test_content_queue_api.py`
- `tests/integration/test_content_studio_terminology.py`
- `tests/integration/test_content_studio_video_qa.py`
- `tests/integration/test_creative_quality.py`
- `tests/integration/test_cross_locale_fact_review.py`
- `tests/integration/test_cross_locale_fact_review_ui.py`
- `tests/integration/test_deletion_persistence.py`
- `tests/integration/test_design_tokens_ui.py`
- `tests/integration/test_dist_010_fake_workflow.py`
- `tests/integration/test_dist_011_webhook_ingress.py`
- `tests/integration/test_douyin_comment_jobs.py`
- `tests/integration/test_douyin_reply_binding.py`
- `tests/integration/test_draft_revisions_api.py`
- `tests/integration/test_draft_revisions_ui.py`
- `tests/integration/test_eval_001_offline_gateway.py`
- `tests/integration/test_feedback_core_002_recommendation.py`
- `tests/integration/test_feedback_core_003_migration.py`
- `tests/integration/test_feedback_core_004_migration.py`
- `tests/integration/test_feedback_core_005_migration.py`
- `tests/integration/test_feedback_exp_001_migration.py`
- `tests/integration/test_found_003a_connection_fixture.py`
- `tests/integration/test_found_003b_fake_storage.py`
- `tests/integration/test_found_003d_polling_config.py`
- `tests/integration/test_found_004b_outbox_integration.py`
- `tests/integration/test_found_004c_task_claim_integration.py`
- `tests/integration/test_found_004d_failure_retry_integration.py`
- `tests/integration/test_found_004e_replay_integration.py`
- `tests/integration/test_found_005_observability_integration.py`
- `tests/integration/test_found_006a_metrics_integration.py`
- `tests/integration/test_found_006b_tracing_cost_integration.py`
- `tests/integration/test_found_007a_openapi_integration.py`
- `tests/integration/test_found_007b_events_integration.py`
- `tests/integration/test_found_008_control_plane_integration.py`
- `tests/integration/test_found_009_fixture_storage.py`
- `tests/integration/test_foundation_bootstrap.py`
- `tests/integration/test_foundation_failure_facade.py`
- `tests/integration/test_foundation_worker_runtime.py`
- `tests/integration/test_generation_job_api.py`
- `tests/integration/test_geo_content_001.py`
- `tests/integration/test_geo_content_002.py`
- `tests/integration/test_geo_content_003.py`
- `tests/integration/test_geo_region_001.py`
- `tests/integration/test_geo_region_002_migration.py`
- `tests/integration/test_geo_region_002_site_render.py`
- `tests/integration/test_graph_persistence.py`
- `tests/integration/test_human_handoff.py`
- `tests/integration/test_iam_core_001_api.py`
- `tests/integration/test_impact_tracking_api.py`
- `tests/integration/test_impact_tracking_ui.py`
- `tests/integration/test_knowledge_api.py`
- `tests/integration/test_knowledge_core_api.py`
- `tests/integration/test_local_draft_api.py`
- `tests/integration/test_local_recovery_drill.py`
- `tests/integration/test_media_001.py`
- `tests/integration/test_media_001_migration.py`
- `tests/integration/test_media_002.py`
- `tests/integration/test_media_002_migration.py`
- `tests/integration/test_media_003a.py`
- `tests/integration/test_media_003a_migration.py`
- `tests/integration/test_media_003b.py`
- `tests/integration/test_media_003b_migration.py`
- `tests/integration/test_media_003c.py`
- `tests/integration/test_media_003c_migration.py`
- `tests/integration/test_media_004a.py`
- `tests/integration/test_media_004a_migration.py`
- `tests/integration/test_media_004b.py`
- `tests/integration/test_media_004b_migration.py`
- `tests/integration/test_media_005a_migration.py`
- `tests/integration/test_media_005b_migration.py`
- `tests/integration/test_media_006_migration.py`
- `tests/integration/test_media_backup.py`
- `tests/integration/test_media_catalog_api.py`
- `tests/integration/test_media_workspace_ui.py`
- `tests/integration/test_model_001_optional_provider.py`
- `tests/integration/test_motion_scene_cache.py`
- `tests/integration/test_motion_shot_library_render.py`
- `tests/integration/test_operations_policy_api.py`
- `tests/integration/test_owned_site_api.py`
- `tests/integration/test_owned_site_ui.py`
- `tests/integration/test_pilot_expansion.py`
- `tests/integration/test_pilot_expansion_ui.py`
- `tests/integration/test_pilot_operations_api.py`
- `tests/integration/test_platform_browser_api.py`
- `tests/integration/test_provenance.py`
- `tests/integration/test_publishing_experiments_api.py`
- `tests/integration/test_publishing_experiments_ui.py`
- `tests/integration/test_rights_api.py`
- `tests/integration/test_rights_guard_api.py`
- `tests/integration/test_s3_storage_protocol.py`
- `tests/integration/test_shot_library_editor_ui.py`
- `tests/integration/test_site_001.py`
- `tests/integration/test_site_002.py`
- `tests/integration/test_site_003.py`
- `tests/integration/test_site_004_migration.py`
- `tests/integration/test_site_004_quality.py`
- `tests/integration/test_source_collection_api.py`
- `tests/integration/test_source_library_api.py`
- `tests/integration/test_source_library_ui.py`
- `tests/integration/test_studio_contributions.py`
- `tests/integration/test_studio_contributions_ui.py`
- `tests/integration/test_studio_experiments.py`
- `tests/integration/test_studio_experiments_ui.py`
- `tests/integration/test_studio_series.py`
- `tests/integration/test_studio_series_ui.py`
- `tests/integration/test_sup_001_migration.py`
- `tests/integration/test_sup_002_migration.py`
- `tests/integration/test_support_account_context.py`
- `tests/integration/test_support_handoff_api.py`
- `tests/integration/test_support_handoff_ui.py`
- `tests/integration/test_support_knowledge_evidence.py`
- `tests/integration/test_support_knowledge_ui.py`
- `tests/integration/test_support_reply_quality.py`
- `tests/integration/test_support_thread_api.py`
- `tests/integration/test_support_thread_ui.py`
- `tests/integration/test_terminology_api.py`
- `tests/integration/test_terminology_ui.py`
- `tests/integration/test_topic_brief.py`
- `tests/integration/test_topic_calendar.py`
- `tests/integration/test_topic_evaluation_api.py`
- `tests/integration/test_topic_evaluation_ui.py`
- `tests/integration/test_topic_grounding_api.py`
- `tests/integration/test_topic_grounding_ui.py`
- `tests/integration/test_topic_opportunity.py`
- `tests/integration/test_topic_pool_api.py`
- `tests/integration/test_topic_pool_ui.py`
- `tests/integration/test_topic_signal_import.py`
- `tests/integration/test_topic_state_machine.py`
- `tests/integration/test_topic_taxonomy_persistence.py`
- `tests/integration/test_variant_draft.py`
- `tests/integration/test_variant_store.py`
- `tests/integration/test_workflow_core_002_api.py`
- `tests/integration/test_workflow_launcher.py`
- `tests/integration/test_workflow_runtime.py`
- `tests/integration/test_workspace_accessibility_ui.py`
- `tests/integration/test_workspace_navigation_ui.py`
- `tests/integration/test_workspace_recent_ui.py`
- `tests/integration/test_workspace_state_ui.py`
- `tests/integration/test_workspace_ui_acceptance.py`
- `tests/integration/test_workspace_visuals_ui.py`
- `tests/integration/test_xhs_browser_preparation.py`
- `tests/integration/test_xhs_inbox_import_ui.py`
- `tests/integration/test_xhs_inbox_navigation.py`
- `tests/integration/test_xhs_inbox_operator.py`
- `tests/integration/test_xhs_launch_status.py`
- `tests/integration/test_xhs_reply_authorization.py`
- `tests/integration/test_xhs_reply_ui.py`
- `tests/integration/test_xhs_reply_worker.py`
- `tests/integration/test_youtube_browser_wizard.py`
- `tests/integration/test_zpproxy_responses.py`
- `tests/postgres/conftest.py`
- `tests/postgres/test_foundation_workers.py`
- `tests/postgres/test_graph_workers.py`
- `tests/unit/agent/test_ledger.py`
- `tests/unit/agent/test_planner.py`
- `tests/unit/agent/test_qa.py`
- `tests/unit/agent/test_registry.py`
- `tests/unit/agent/test_research.py`
- `tests/unit/agent/test_rights_provenance.py`
- `tests/unit/agent/test_runner.py`
- `tests/unit/agent/test_tools.py`
- `tests/unit/agent/test_transform.py`
- `tests/unit/analytics/test_geo_quality_service.py`
- `tests/unit/analytics/test_kpi_service.py`
- `tests/unit/analytics/test_metric_definition_service.py`
- `tests/unit/analytics/test_observation_service.py`
- `tests/unit/approval/test_service.py`
- `tests/unit/audit/test_deletion.py`
- `tests/unit/audit/test_recovery.py`
- `tests/unit/audit/test_service.py`
- `tests/unit/canonical_content/test_lineage.py`
- `tests/unit/canonical_content/test_service.py`
- `tests/unit/content_studio/test_audio.py`
- `tests/unit/content_studio/test_contributions.py`
- `tests/unit/content_studio/test_draft_revisions.py`
- `tests/unit/content_studio/test_editorial.py`
- `tests/unit/content_studio/test_experiments.py`
- `tests/unit/content_studio/test_impact_tracking.py`
- `tests/unit/content_studio/test_jobs.py`
- `tests/unit/content_studio/test_motion.py`
- `tests/unit/content_studio/test_performance.py`
- `tests/unit/content_studio/test_recording.py`
- `tests/unit/content_studio/test_series.py`
- `tests/unit/content_studio/test_service.py`
- `tests/unit/content_studio/test_shot_library.py`
- `tests/unit/content_studio/test_source_collection.py`
- `tests/unit/content_studio/test_source_import.py`
- `tests/unit/content_studio/test_source_library.py`
- `tests/unit/content_studio/test_video.py`
- `tests/unit/content_studio/test_video_qa.py`
- `tests/unit/distribution/test_deadletter.py`
- `tests/unit/distribution/test_fake.py`
- `tests/unit/distribution/test_idempotency.py`
- `tests/unit/distribution/test_killswitch.py`
- `tests/unit/distribution/test_manual.py`
- `tests/unit/distribution/test_matrix.py`
- `tests/unit/distribution/test_package_storage.py`
- `tests/unit/distribution/test_ports.py`
- `tests/unit/distribution/test_reconcile.py`
- `tests/unit/distribution/test_retry.py`
- `tests/unit/distribution/test_service.py`
- `tests/unit/distribution/test_target_immutability.py`
- `tests/unit/distribution/test_vertical_slice.py`
- `tests/unit/distribution/test_webhook.py`
- `tests/unit/distribution_account/test_connections.py`
- `tests/unit/distribution_account/test_service.py`
- `tests/unit/distribution_oauth/test_service.py`
- `tests/unit/evaluation/test_service.py`
- `tests/unit/feedback/test_contracts.py`
- `tests/unit/feedback/test_experiment_service.py`
- `tests/unit/feedback/test_feedback_action.py`
- `tests/unit/feedback/test_feedback_item_service.py`
- `tests/unit/feedback/test_feedback_recommendation.py`
- `tests/unit/feedback/test_live_feedback_service.py`
- `tests/unit/feedback/test_recommendation_service.py`
- `tests/unit/geo_content/test_fixture_service.py`
- `tests/unit/geo_content/test_geo_run_service.py`
- `tests/unit/geo_content/test_rules_adversarial.py`
- `tests/unit/geo_content/test_service.py`
- `tests/unit/geo_region/test_policy.py`
- `tests/unit/geo_region/test_region_service.py`
- `tests/unit/geo_region/test_service.py`
- `tests/unit/iam/test_console_auth.py`
- `tests/unit/iam/test_console_permissions.py`
- `tests/unit/iam/test_security.py`
- `tests/unit/iam/test_service.py`
- `tests/unit/knowledge/test_core_service.py`
- `tests/unit/knowledge/test_service.py`
- `tests/unit/knowledge_site/test_site_page.py`
- `tests/unit/knowledge_site/test_site_quality.py`
- `tests/unit/knowledge_site/test_site_render.py`
- `tests/unit/knowledge_site/test_site_structured_data.py`
- `tests/unit/langchain/test_compatibility.py`
- `tests/unit/langchain/test_ports.py`
- `tests/unit/media/test_catalog.py`
- `tests/unit/media/test_download_ticket.py`
- `tests/unit/media/test_image_manifest.py`
- `tests/unit/media/test_lifecycle.py`
- `tests/unit/media/test_media_asset_lineage_service.py`
- `tests/unit/media/test_media_content_qa_service.py`
- `tests/unit/media/test_media_coordination.py`
- `tests/unit/media/test_media_output_spec_service.py`
- `tests/unit/media/test_media_qa_service.py`
- `tests/unit/media/test_media_render_retry_service.py`
- `tests/unit/media/test_media_render_service.py`
- `tests/unit/media/test_media_script_service.py`
- `tests/unit/media/test_media_storyboard_service.py`
- `tests/unit/media/test_media_subtitle_service.py`
- `tests/unit/media/test_media_visual_asset_service.py`
- `tests/unit/media/test_workspace_references.py`
- `tests/unit/model_gateway/test_approved_provider.py`
- `tests/unit/model_gateway/test_budget.py`
- `tests/unit/model_gateway/test_gateway.py`
- `tests/unit/model_gateway/test_service.py`
- `tests/unit/operations/test_account_health.py`
- `tests/unit/operations/test_browser_recovery.py`
- `tests/unit/operations/test_browser_scheduler.py`
- `tests/unit/operations/test_business_backup.py`
- `tests/unit/operations/test_content_queue.py`
- `tests/unit/operations/test_offline_backup.py`
- `tests/unit/operations/test_pilot.py`
- `tests/unit/operations/test_policy.py`
- `tests/unit/operations/test_runtime.py`
- `tests/unit/orchestration/test_content_graph.py`
- `tests/unit/orchestration/test_human_tasks.py`
- `tests/unit/orchestration/test_langgraph_adapter.py`
- `tests/unit/orchestration/test_ports_and_replay.py`
- `tests/unit/orchestration/test_postgres_human_tasks.py`
- `tests/unit/orchestration/test_postgres_persistence.py`
- `tests/unit/orchestration/test_production_boundaries.py`
- `tests/unit/orchestration/test_runtime.py`
- `tests/unit/orchestration/test_state_lint.py`
- `tests/unit/orchestration/test_task_feedback_topology.py`
- `tests/unit/platform_adapter/test_browser_identity.py`
- `tests/unit/platform_adapter/test_browser_launch_handoff.py`
- `tests/unit/platform_adapter/test_browser_operator.py`
- `tests/unit/platform_adapter/test_browser_recovery.py`
- `tests/unit/platform_adapter/test_browser_reservations.py`
- `tests/unit/platform_adapter/test_browser_visibility.py`
- `tests/unit/platform_adapter/test_delivery_bridge.py`
- `tests/unit/platform_adapter/test_fake_official_server.py`
- `tests/unit/platform_adapter/test_publish_receipts.py`
- `tests/unit/policy/test_expiry.py`
- `tests/unit/policy/test_gate.py`
- `tests/unit/production/test_region_rules.py`
- `tests/unit/production/test_terminology.py`
- `tests/unit/production/test_variant_draft.py`
- `tests/unit/provenance/test_rights.py`
- `tests/unit/provenance/test_rights_guard.py`
- `tests/unit/provenance/test_source.py`
- `tests/unit/qa/test_advanced.py`
- `tests/unit/qa/test_container_runner.py`
- `tests/unit/qa/test_cross_locale.py`
- `tests/unit/qa/test_sandbox.py`
- `tests/unit/qa/test_service.py`
- `tests/unit/scheduler/test_service.py`
- `tests/unit/support/test_automatic_reply_store.py`
- `tests/unit/support/test_handoff.py`
- `tests/unit/support/test_inbox_service.py`
- `tests/unit/support/test_thread_context.py`
- `tests/unit/support/test_xhs_inbox_import.py`
- `tests/unit/test_browser_capabilities.py`
- `tests/unit/test_browser_reply_store.py`
- `tests/unit/test_comment_worker_diagnostics.py`
- `tests/unit/test_console_provider.py`
- `tests/unit/test_douyin_comments.py`
- `tests/unit/test_found_009_testkit.py`
- `tests/unit/test_found_010_platform_registry.py`
- `tests/unit/test_local_demo_generator.py`
- `tests/unit/test_local_reply_generator.py`
- `tests/unit/test_local_storage.py`
- `tests/unit/test_platform_routing.py`
- `tests/unit/topic/test_brief.py`
- `tests/unit/topic/test_calendar.py`
- `tests/unit/topic/test_evaluation.py`
- `tests/unit/topic/test_grounding.py`
- `tests/unit/topic/test_opportunity.py`
- `tests/unit/topic/test_pool.py`
- `tests/unit/topic/test_service.py`
- `tests/unit/topic/test_signal_import.py`
- `tests/unit/topic/test_state_machine.py`
- `tests/unit/workflow/test_dispatcher.py`
- `tests/unit/workflow/test_service.py`

## Uncommitted changes

- ` M "docs/\345\256\242\346\234\215\345\233\236\345\244\215\347\255\226\347\225\245\346\226\271\346\241\210.md"`
- ` M adapters/douyin/comment_jobs.py`
- ` M adapters/platform_browser/operator.py`
- ` M adapters/platform_browser/reservations.py`
- ` M adapters/platform_browser/youtube.py`
- ` M adapters/xiaohongshu/browser.py`
- ` M adapters/xiaohongshu/inbox.py`
- ` M adapters/xiaohongshu/operator.py`
- ` M adapters/xiaohongshu/session.py`
- ` M apps/api/main.py`
- ` M apps/knowledge-site/README.md`
- ` M apps/web-console/src/assets/content-performance-controls.js`
- ` M apps/web-console/src/assets/creative-studio-controls.js`
- ` M apps/web-console/src/assets/editorial-support-controls.js`
- ` M apps/web-console/src/assets/imagegen-manifest.json`
- ` M apps/web-console/src/assets/motion-continuous-storyboard.html`
- ` M apps/web-console/src/assets/product-finish.css`
- ` M apps/web-console/src/assets/publishing-queue.js`
- ` M apps/web-console/src/assets/studio-generation-jobs.js`
- ` M apps/web-console/src/assets/workspace-design.css`
- ` M apps/web-console/src/assets/workspace-design.js`
- ` M apps/web-console/src/assets/youtube-publish-controls.js`
- ` M apps/web-console/src/index.html`
- ` M docs/douyin-comment-automation.md`
- ` M docs/repo-inventory.md`
- ` M docs/runbooks/foundation-bootstrap.md`
- ` M infra/foundation/task_claim.py`
- ` M infra/foundation/task_queue.py`
- ` M integrations/langchain/model.py`
- ` M integrations/langchain/responses.py`
- ` M modules/agent/__init__.py`
- ` M modules/agent/ledger.py`
- ` M modules/agent/planner.py`
- ` M modules/agent/qa.py`
- ` M modules/agent/registry.py`
- ` M modules/agent/research.py`
- ` M modules/agent/rights_provenance.py`
- ` M modules/agent/runner.py`
- ` M modules/agent/tools.py`
- ` M modules/agent/transform.py`
- ` M modules/content_studio/__init__.py`
- ` M modules/content_studio/creative.py`
- ` M modules/content_studio/jobs.py`
- ` M modules/content_studio/motion.py`
- ` M modules/content_studio/performance.py`
- ` M modules/content_studio/recording.py`
- ` M modules/content_studio/service.py`
- ` M modules/content_studio/video.py`
- ` M modules/iam/domain/models.py`
- ` M modules/knowledge/core_service.py`
- ` M modules/knowledge/service.py`
- ` M modules/model_gateway/console_provider.py`
- ` M modules/operations/content_queue.py`
- ` M modules/operations/pilot.py`
- ` M modules/operations/policy.py`
- ` M modules/production/terminology.py`
- ` M modules/provenance/guard.py`
- ` M modules/provenance/rights.py`
- ` M modules/provenance/source.py`
- ` M modules/qa/__init__.py`
- ` M modules/support/browser_reply_store.py`
- ` M modules/support/context.py`
- ` M modules/support/local_reply_generator.py`
- ` M modules/support/reply_style.py`
- ` M modules/topic/__init__.py`
- ` M modules/topic/brief.py`
- ` M modules/topic/opportunity.py`
- ` M orchestration/__init__.py`
- ` M orchestration/content.py`
- ` M orchestration/human.py`
- ` M orchestration/nodes.py`
- ` M orchestration/routers.py`
- ` M orchestration/runtime.py`
- ` M packages/contracts/README.md`
- ` M packages/contracts/jsonschema/source.schema.json`
- ` M packages/contracts/jsonschema/topic-brief.schema.json`
- ` M packages/db/migrations/env.py`
- ` M packages/db/migrations/versions/20260918_know_002.py`
- ` M packages/db/migrations/versions/20260921_feedback_exp_001.py`
- ` M pyproject.toml`
- ` M requirements.lock`
- ` M requirements.txt`
- ` M scripts/bootstrap_foundation_db.py`
- ` M scripts/check_architecture.py`
- ` M scripts/check_json_schemas.py`
- ` M scripts/check_task_card_precision.py`
- ` M scripts/douyin-comment-worker.py`
- ` M scripts/generate_json_schemas.py`
- ` M scripts/open-platform-session.py`
- ` M scripts/open-xhs-session.py`
- ` M scripts/prepare-xhs-draft.py`
- ` M scripts/render-motion-video.py`
- ` M scripts/repo_inventory.py`
- ` M scripts/start-workflow.ps1`
- ` M scripts/start-xhs-login.py`
- ` M tests/contract/test_found_000_inventory.py`
- ` M tests/contract/test_found_002_runtime_entries.py`
- ` M tests/contract/test_found_011_architecture_guard.py`
- ` M tests/integration/test_console_startup.py`
- ` M tests/integration/test_content_editorial_rewrite.py`
- ` M tests/integration/test_content_performance_api.py`
- ` M tests/integration/test_content_queue_api.py`
- ` M tests/integration/test_creative_quality.py`
- ` M tests/integration/test_knowledge_api.py`
- ` M tests/integration/test_local_draft_api.py`
- ` M tests/integration/test_operations_policy_api.py`
- ` M tests/integration/test_platform_browser_api.py`
- ` M tests/integration/test_support_account_context.py`
- ` M tests/integration/test_support_reply_quality.py`
- ` M tests/integration/test_xhs_inbox_navigation.py`
- ` M tests/integration/test_xhs_inbox_operator.py`
- ` M tests/integration/test_youtube_browser_wizard.py`
- ` M tests/unit/agent/test_ledger.py`
- ` M tests/unit/agent/test_registry.py`
- ` M tests/unit/agent/test_runner.py`
- ` M tests/unit/agent/test_tools.py`
- ` M tests/unit/content_studio/test_motion.py`
- ` M tests/unit/content_studio/test_performance.py`
- ` M tests/unit/content_studio/test_service.py`
- ` M tests/unit/content_studio/test_video.py`
- ` M tests/unit/operations/test_content_queue.py`
- ` M tests/unit/operations/test_policy.py`
- ` M tests/unit/orchestration/test_runtime.py`
- ` M tests/unit/platform_adapter/test_browser_operator.py`
- ` M tests/unit/platform_adapter/test_browser_reservations.py`
- ` M tests/unit/production/test_terminology.py`
- ` M tests/unit/test_console_provider.py`
- ` M tests/unit/test_local_reply_generator.py`
- `?? adapters/platform_browser/identity.py`
- `?? adapters/platform_browser/reservations_v2.sql`
- `?? adapters/platform_browser/state.py`
- `?? adapters/platform_browser/visibility.py`
- `?? apps/api/collaboration.py`
- `?? apps/api/collaboration_assets/index.html`
- `?? apps/api/collaboration_assets/portal.css`
- `?? apps/api/collaboration_assets/portal.js`
- `?? apps/api/console_auth.py`
- `?? apps/api/expansion.py`
- `?? apps/knowledge-site/scripts/owned_release.py`
- `?? apps/knowledge-site/src/site.css`
- `?? apps/media_backup.py`
- `?? apps/media_workspace.py`
- `?? apps/web-console/src/assets/account-health.css`
- `?? apps/web-console/src/assets/account-health.js`
- `?? apps/web-console/src/assets/account-table.js`
- `?? apps/web-console/src/assets/browser-recovery.css`
- `?? apps/web-console/src/assets/browser-recovery.js`
- `?? apps/web-console/src/assets/browser-scheduling.css`
- `?? apps/web-console/src/assets/browser-scheduling.js`
- `?? apps/web-console/src/assets/collaboration-controls.js`
- `?? apps/web-console/src/assets/column-performance.js`
- `?? apps/web-console/src/assets/console-auth.css`
- `?? apps/web-console/src/assets/console-auth.js`
- `?? apps/web-console/src/assets/content-card.js`
- `?? apps/web-console/src/assets/content-components.css`
- `?? apps/web-console/src/assets/content-costs.js`
- `?? apps/web-console/src/assets/content-editor-page.js`
- `?? apps/web-console/src/assets/content-extensions.js`
- `?? apps/web-console/src/assets/content-quality.js`
- `?? apps/web-console/src/assets/design-tokens.css`
- `?? apps/web-console/src/assets/impact-tracking.css`
- `?? apps/web-console/src/assets/impact-tracking.js`
- `?? apps/web-console/src/assets/inbox-workspace.js`
- `?? apps/web-console/src/assets/media-workspace.css`
- `?? apps/web-console/src/assets/media-workspace.js`
- `?? apps/web-console/src/assets/owned-site.js`
- `?? apps/web-console/src/assets/pilot-expansion.js`
- `?? apps/web-console/src/assets/platform-capabilities.css`
- `?? apps/web-console/src/assets/platform-capabilities.js`
- `?? apps/web-console/src/assets/publish-action-group.js`
- `?? apps/web-console/src/assets/publishing-experiments.js`
- `?? apps/web-console/src/assets/publishing-queue-view.js`
- `?? apps/web-console/src/assets/runtime-config.js`
- `?? apps/web-console/src/assets/source-collection.css`
- `?? apps/web-console/src/assets/source-collection.js`
- `?? apps/web-console/src/assets/source-library.css`
- `?? apps/web-console/src/assets/source-library.js`
- `?? apps/web-console/src/assets/studio-contributions.js`
- `?? apps/web-console/src/assets/studio-experiments.js`
- `?? apps/web-console/src/assets/studio-fact-review.js`
- `?? apps/web-console/src/assets/studio-revisions.css`
- `?? apps/web-console/src/assets/studio-revisions.js`
- `?? apps/web-console/src/assets/studio-series.css`
- `?? apps/web-console/src/assets/studio-series.js`
- `?? apps/web-console/src/assets/support-knowledge.css`
- `?? apps/web-console/src/assets/terminology-workbench.css`
- `?? apps/web-console/src/assets/terminology-workbench.js`
- `?? apps/web-console/src/assets/topic-evaluation.css`
- `?? apps/web-console/src/assets/topic-evaluation.js`
- `?? apps/web-console/src/assets/topic-grounding.css`
- `?? apps/web-console/src/assets/topic-grounding.js`
- `?? apps/web-console/src/assets/topic-pool.css`
- `?? apps/web-console/src/assets/topic-pool.js`
- `?? apps/web-console/src/assets/workflow-backup.js`
- `?? apps/web-console/src/assets/workspace-accessibility.css`
- `?? apps/web-console/src/assets/workspace-accessibility.js`
- `?? apps/web-console/src/assets/workspace-navigation.css`
- `?? apps/web-console/src/assets/workspace-navigation.js`
- `?? apps/web-console/src/assets/workspace-render.js`
- `?? apps/web-console/src/assets/workspace-state.css`
- `?? apps/web-console/src/assets/workspace-state.js`
- `?? apps/web-console/src/assets/xhs-inbox-controls.js`
- `?? apps/workspace_services.py`
- `?? docs/adr/ADR-003-browser-first-incremental-development.md`
- `?? docs/adr/ADR-004-workspace-contracts-and-local-state.md`
- `?? docs/audits/workspace-overall-2026-11-03.md`
- `?? docs/bidirectional-topic-pool.md`
- `?? docs/browser-development-plan.md`
- `?? docs/design-system.md`
- `?? docs/evidence/browser-a01.md`
- `?? docs/evidence/browser-a04.md`
- `?? docs/evidence/browser-a05.md`
- `?? docs/evidence/browser-a06.md`
- `?? docs/evidence/browser-a07.md`
- `?? docs/evidence/browser-a08.md`
- `?? docs/evidence/browser-a09.md`
- `?? docs/evidence/browser-a10.md`
- `?? docs/evidence/browser-a11.md`
- `?? docs/evidence/browser-a12.md`
- `?? docs/evidence/browser-c01.md`
- `?? docs/evidence/browser-c02.md`
- `?? docs/evidence/browser-c03.md`
- `?? docs/evidence/browser-c04.md`
- `?? docs/evidence/browser-c05.md`
- `?? docs/evidence/browser-c06.md`
- `?? docs/evidence/browser-c07.md`
- `?? docs/evidence/browser-c08.md`
- `?? docs/evidence/browser-c09.md`
- `?? docs/evidence/browser-c10.md`
- `?? docs/evidence/browser-c11.md`
- `?? docs/evidence/browser-c12.md`
- `?? docs/evidence/browser-g01-audit.md`
- `?? docs/evidence/browser-g02-audit.md`
- `?? docs/evidence/browser-g03-audit.md`
- `?? docs/evidence/browser-g03-catalog.md`
- `?? docs/evidence/browser-g03-foundation.md`
- `?? docs/evidence/browser-g03-paired-backup.md`
- `?? docs/evidence/browser-g03-reference-preview.md`
- `?? docs/evidence/browser-g03-writer-coordination.md`
- `?? docs/evidence/browser-g04-import.md`
- `?? docs/evidence/browser-g05-costs.md`
- `?? docs/evidence/browser-g06-columns.md`
- `?? docs/evidence/browser-g07-experiments.md`
- `?? docs/evidence/browser-g08-owned-site.md`
- `?? docs/evidence/browser-g09-collaboration.md`
- `?? docs/evidence/browser-g10-expansion.md`
- `?? docs/evidence/browser-s01.md`
- `?? docs/evidence/browser-s02-audit.md`
- `?? docs/evidence/browser-s03-audit.md`
- `?? docs/evidence/browser-s04-audit.md`
- `?? docs/evidence/browser-s05-audit.md`
- `?? docs/evidence/browser-u01.md`
- `?? docs/evidence/browser-u02.md`
- `?? docs/evidence/browser-u03-audit.md`
- `?? docs/evidence/browser-u03-u06-acceptance.md`
- `?? docs/evidence/browser-u04-audit.md`
- `?? docs/evidence/browser-u05-audit.md`
- `?? docs/evidence/browser-u06-audit.md`
- `?? docs/evidence/browser-u07-audit.md`
- `?? docs/evidence/browser-u08-audit.md`
- `?? docs/evidence/browser-u09-audit.md`
- `?? docs/evidence/browser-u10-audit.md`
- `?? docs/evidence/browser-u11-audit.md`
- `?? docs/evidence/browser-u12-audit.md`
- `?? docs/evidence/browser-v01.md`
- `?? docs/evidence/browser-v02.md`
- `?? docs/evidence/browser-v03.md`
- `?? docs/evidence/browser-v04.md`
- `?? docs/evidence/browser-v05.md`
- `?? docs/evidence/browser-w01.md`
- `?? docs/evidence/browser-w02.md`
- `?? docs/evidence/browser-w03.md`
- `?? docs/evidence/browser-w04.md`
- `?? docs/evidence/browser-w05.md`
- `?? docs/evidence/project-regression-2026-11-03.md`
- `?? docs/evidence/workspace-architecture-decoupling.md`
- `?? docs/foundation/architecture-guard-v2.yaml`
- `?? docs/foundation/architecture-guard-v3.yaml`
- `?? docs/platform-capabilities.json`
- `?? docs/runbooks/account-health-and-stop.md`
- `?? docs/runbooks/browser-publish-recovery.md`
- `?? docs/runbooks/browser-scheduling.md`
- `?? docs/runbooks/collaboration.md`
- `?? docs/runbooks/console-identities.md`
- `?? docs/runbooks/media-reference-coordination.md`
- `?? docs/runbooks/pilot-expansion.md`
- `?? docs/runbooks/postgres-worker-acceptance.md`
- `?? docs/runbooks/terminology-workflow.md`
- `?? docs/runbooks/workflow-backup-and-restore.md`
- `?? docs/runbooks/workflow-production.md`
- `?? docs/runbooks/workspace-media-backup.md`
- `?? docs/runbooks/workspace-media-registration.md`
- `?? docs/runbooks/workspace-service-composition.md`
- `?? docs/runbooks/workspace-visual-regression.md`
- `?? docs/source-collection.md`
- `?? docs/source-library.md`
- `?? docs/task-registry-browser.yaml`
- `?? docs/tasks/BROWSER-A01.md`
- `?? docs/tasks/BROWSER-A04.md`
- `?? docs/tasks/BROWSER-A05.md`
- `?? docs/tasks/BROWSER-A06.md`
- `?? docs/tasks/BROWSER-A07.md`
- `?? docs/tasks/BROWSER-A08.md`
- `?? docs/tasks/BROWSER-A09.md`
- `?? docs/tasks/BROWSER-A10.md`
- `?? docs/tasks/BROWSER-A11.md`
- `?? docs/tasks/BROWSER-A12.md`
- `?? docs/tasks/BROWSER-C01.md`
- `?? docs/tasks/BROWSER-C02.md`
- `?? docs/tasks/BROWSER-C03.md`
- `?? docs/tasks/BROWSER-C04.md`
- `?? docs/tasks/BROWSER-C05.md`
- `?? docs/tasks/BROWSER-C06.md`
- `?? docs/tasks/BROWSER-C07.md`
- `?? docs/tasks/BROWSER-C08.md`
- `?? docs/tasks/BROWSER-C09.md`
- `?? docs/tasks/BROWSER-C10.md`
- `?? docs/tasks/BROWSER-C11.md`
- `?? docs/tasks/BROWSER-C12.md`
- `?? docs/tasks/BROWSER-G01.md`
- `?? docs/tasks/BROWSER-G02.md`
- `?? docs/tasks/BROWSER-G03.md`
- `?? docs/tasks/BROWSER-G04.md`
- `?? docs/tasks/BROWSER-G05.md`
- `?? docs/tasks/BROWSER-G06.md`
- `?? docs/tasks/BROWSER-G07.md`
- `?? docs/tasks/BROWSER-G08.md`
- `?? docs/tasks/BROWSER-G09.md`
- `?? docs/tasks/BROWSER-G10.md`
- `?? docs/tasks/BROWSER-S01.md`
- `?? docs/tasks/BROWSER-S02.md`
- `?? docs/tasks/BROWSER-S03.md`
- `?? docs/tasks/BROWSER-S04.md`
- `?? docs/tasks/BROWSER-S05.md`
- `?? docs/tasks/BROWSER-U01.md`
- `?? docs/tasks/BROWSER-U02.md`
- `?? docs/tasks/BROWSER-U03.md`
- `?? docs/tasks/BROWSER-U04.md`
- `?? docs/tasks/BROWSER-U05.md`
- `?? docs/tasks/BROWSER-U06.md`
- `?? docs/tasks/BROWSER-U07.md`
- `?? docs/tasks/BROWSER-U08.md`
- `?? docs/tasks/BROWSER-U09.md`
- `?? docs/tasks/BROWSER-U10.md`
- `?? docs/tasks/BROWSER-U11.md`
- `?? docs/tasks/BROWSER-U12.md`
- `?? docs/tasks/BROWSER-V01.md`
- `?? docs/tasks/BROWSER-V02.md`
- `?? docs/tasks/BROWSER-V03.md`
- `?? docs/tasks/BROWSER-V04.md`
- `?? docs/tasks/BROWSER-V05.md`
- `?? docs/tasks/BROWSER-W01.md`
- `?? docs/tasks/BROWSER-W02.md`
- `?? docs/tasks/BROWSER-W03.md`
- `?? docs/tasks/BROWSER-W04.md`
- `?? docs/tasks/BROWSER-W05.md`
- `?? docs/topic-evaluation.md`
- `?? docs/topic-grounding.md`
- `?? docs/workspace-navigation.md`
- `?? infra/foundation/local_json.py`
- `?? infra/foundation/local_storage.py`
- `?? infra/foundation/s3_storage.py`
- `?? modules/content_studio/collaboration.py`
- `?? modules/content_studio/column_performance.py`
- `?? modules/content_studio/contributions.py`
- `?? modules/content_studio/costs.py`
- `?? modules/content_studio/douyin_performance_export.py`
- `?? modules/content_studio/draft_revisions.py`
- `?? modules/content_studio/experiments.py`
- `?? modules/content_studio/impact_tracking.py`
- `?? modules/content_studio/owned_site.py`
- `?? modules/content_studio/publishing_experiments.py`
- `?? modules/content_studio/series.py`
- `?? modules/content_studio/shot_library.py`
- `?? modules/content_studio/source_collection.py`
- `?? modules/content_studio/source_collections_v2.sql`
- `?? modules/content_studio/source_library.py`
- `?? modules/content_studio/source_materials_v1.sql`
- `?? modules/content_studio/source_ports.py`
- `?? modules/content_studio/source_topic_pool_v3.sql`
- `?? modules/content_studio/video_qa.py`
- `?? modules/iam/domain/console_permissions.py`
- `?? modules/iam/infrastructure/__init__.py`
- `?? modules/iam/infrastructure/console_auth.py`
- `?? modules/iam/infrastructure/console_auth_v1.sql`
- `?? modules/media/catalog.py`
- `?? modules/media/download_ticket.py`
- `?? modules/media/image_manifest.py`
- `?? modules/media/workspace_references.py`
- `?? modules/operations/account_health.py`
- `?? modules/operations/approvals.py`
- `?? modules/operations/browser_recovery.py`
- `?? modules/operations/browser_scheduler.py`
- `?? modules/operations/business_backup.py`
- `?? modules/operations/capabilities.py`
- `?? modules/operations/expansion.py`
- `?? modules/operations/offline_backup.py`
- `?? modules/operations/runtime.py`
- `?? modules/qa/container_runner.py`
- `?? modules/qa/cross_locale.py`
- `?? modules/support/automatic_reply_store.py`
- `?? modules/support/browser_reply_guard.py`
- `?? modules/support/handoff.py`
- `?? modules/support/knowledge_evidence.py`
- `?? modules/support/ports/authorization.py`
- `?? modules/support/ports/reply_generation.py`
- `?? modules/support/reply_service.py`
- `?? modules/topic/evaluation.py`
- `?? modules/topic/grounding.py`
- `?? modules/topic/pool.py`
- `?? modules/topic/ports/grounding.py`
- `?? orchestration/persistence.py`
- `?? packages/contracts/browser_media.py`
- `?? packages/contracts/browser_state.py`
- `?? packages/contracts/content_studio.py`
- `?? packages/contracts/jsonschema/agent-definition-v2.schema.json`
- `?? packages/contracts/jsonschema/browser-capability-report.schema.json`
- `?? packages/contracts/jsonschema/browser-recovery.schema.json`
- `?? packages/contracts/jsonschema/browser-visibility-check.schema.json`
- `?? packages/contracts/jsonschema/console-auth.schema.json`
- `?? packages/contracts/jsonschema/content-contribution-record.schema.json`
- `?? packages/contracts/jsonschema/content-editorial-series.schema.json`
- `?? packages/contracts/jsonschema/content-source-collection.schema.json`
- `?? packages/contracts/jsonschema/content-source-library.schema.json`
- `?? packages/contracts/jsonschema/cross-locale-fact-review-output.schema.json`
- `?? packages/contracts/jsonschema/experiment-workspace.schema.json`
- `?? packages/contracts/jsonschema/operations-safety.schema.json`
- `?? packages/contracts/jsonschema/topic-evaluation.schema.json`
- `?? packages/contracts/jsonschema/topic-grounding.schema.json`
- `?? packages/contracts/jsonschema/topic-pool.schema.json`
- `?? packages/contracts/jsonschema/workflow-business-backup.schema.json`
- `?? packages/contracts/jsonschema/workflow-runtime.schema.json`
- `?? packages/contracts/knowledge_errors.py`
- `?? packages/contracts/model_calls.py`
- `?? packages/contracts/placeholder_svg.py`
- `?? packages/contracts/rights_errors.py`
- `?? packages/contracts/source_errors.py`
- `?? packages/contracts/source_json.py`
- `?? packages/contracts/source_library_errors.py`
- `?? packages/contracts/source_rights_errors.py`
- `?? packages/contracts/workspace_identity.py`
- `?? packages/contracts/workspace_persistence.py`
- `?? packages/local_state/README.md`
- `?? packages/local_state/json_records.py`
- `?? packages/local_state/media_coordination.py`
- `?? packages/local_state/ports.py`
- `?? packages/local_state/processes.py`
- `?? requirements-postgres.txt`
- `?? requirements-storage.txt`
- `?? scripts/check_workspace_visuals.py`
- `?? scripts/collect-content-sources.py`
- `?? scripts/manage-console-users.py`
- `?? scripts/media-backup.py`
- `?? scripts/media-lifecycle.py`
- `?? scripts/run_postgres_acceptance.py`
- `?? scripts/start-workflow-production.ps1`
- `?? scripts/validate_imagegen_manifest.py`
- `?? scripts/workflow-backup.py`
- `?? tests/contract/test_workspace_shared_boundaries.py`
- `?? tests/integration/test_account_health_api.py`
- `?? tests/integration/test_account_health_ui.py`
- `?? tests/integration/test_bilingual_motion_canvas.py`
- `?? tests/integration/test_browser_capabilities_api.py`
- `?? tests/integration/test_browser_capability_panel.py`
- `?? tests/integration/test_browser_job_binding.py`
- `?? tests/integration/test_browser_recovery_api.py`
- `?? tests/integration/test_browser_recovery_ui.py`
- `?? tests/integration/test_browser_scheduling_api.py`
- `?? tests/integration/test_browser_scheduling_ui.py`
- `?? tests/integration/test_browser_scheduling_worker_signals.py`
- `?? tests/integration/test_browser_stop_boundaries.py`
- `?? tests/integration/test_browser_visibility_controls.py`
- `?? tests/integration/test_business_backup_api.py`
- `?? tests/integration/test_business_backup_ui.py`
- `?? tests/integration/test_collaboration.py`
- `?? tests/integration/test_column_performance_api.py`
- `?? tests/integration/test_column_performance_ui.py`
- `?? tests/integration/test_console_api_recovery.py`
- `?? tests/integration/test_console_auth_api.py`
- `?? tests/integration/test_console_auth_ui.py`
- `?? tests/integration/test_content_costs_ui.py`
- `?? tests/integration/test_content_image_import_ui.py`
- `?? tests/integration/test_content_performance_ui.py`
- `?? tests/integration/test_content_studio_terminology.py`
- `?? tests/integration/test_content_studio_video_qa.py`
- `?? tests/integration/test_cross_locale_fact_review.py`
- `?? tests/integration/test_cross_locale_fact_review_ui.py`
- `?? tests/integration/test_design_tokens_ui.py`
- `?? tests/integration/test_douyin_comment_jobs.py`
- `?? tests/integration/test_draft_revisions_api.py`
- `?? tests/integration/test_draft_revisions_ui.py`
- `?? tests/integration/test_graph_persistence.py`
- `?? tests/integration/test_human_handoff.py`
- `?? tests/integration/test_impact_tracking_api.py`
- `?? tests/integration/test_impact_tracking_ui.py`
- `?? tests/integration/test_media_backup.py`
- `?? tests/integration/test_media_catalog_api.py`
- `?? tests/integration/test_media_workspace_ui.py`
- `?? tests/integration/test_motion_scene_cache.py`
- `?? tests/integration/test_motion_shot_library_render.py`
- `?? tests/integration/test_owned_site_api.py`
- `?? tests/integration/test_owned_site_ui.py`
- `?? tests/integration/test_pilot_expansion.py`
- `?? tests/integration/test_pilot_expansion_ui.py`
- `?? tests/integration/test_publishing_experiments_api.py`
- `?? tests/integration/test_publishing_experiments_ui.py`
- `?? tests/integration/test_s3_storage_protocol.py`
- `?? tests/integration/test_shot_library_editor_ui.py`
- `?? tests/integration/test_source_collection_api.py`
- `?? tests/integration/test_source_library_api.py`
- `?? tests/integration/test_source_library_ui.py`
- `?? tests/integration/test_studio_contributions.py`
- `?? tests/integration/test_studio_contributions_ui.py`
- `?? tests/integration/test_studio_experiments.py`
- `?? tests/integration/test_studio_experiments_ui.py`
- `?? tests/integration/test_studio_series.py`
- `?? tests/integration/test_studio_series_ui.py`
- `?? tests/integration/test_support_handoff_api.py`
- `?? tests/integration/test_support_handoff_ui.py`
- `?? tests/integration/test_support_knowledge_evidence.py`
- `?? tests/integration/test_support_knowledge_ui.py`
- `?? tests/integration/test_support_thread_api.py`
- `?? tests/integration/test_support_thread_ui.py`
- `?? tests/integration/test_terminology_api.py`
- `?? tests/integration/test_terminology_ui.py`
- `?? tests/integration/test_topic_evaluation_api.py`
- `?? tests/integration/test_topic_evaluation_ui.py`
- `?? tests/integration/test_topic_grounding_api.py`
- `?? tests/integration/test_topic_grounding_ui.py`
- `?? tests/integration/test_topic_pool_api.py`
- `?? tests/integration/test_topic_pool_ui.py`
- `?? tests/integration/test_workflow_launcher.py`
- `?? tests/integration/test_workflow_runtime.py`
- `?? tests/integration/test_workspace_accessibility_ui.py`
- `?? tests/integration/test_workspace_navigation_ui.py`
- `?? tests/integration/test_workspace_recent_ui.py`
- `?? tests/integration/test_workspace_state_ui.py`
- `?? tests/integration/test_workspace_ui_acceptance.py`
- `?? tests/integration/test_workspace_visuals_ui.py`
- `?? tests/integration/test_xhs_inbox_import_ui.py`
- `?? tests/integration/test_xhs_reply_authorization.py`
- `?? tests/integration/test_xhs_reply_ui.py`
- `?? tests/integration/test_xhs_reply_worker.py`
- `?? tests/postgres/conftest.py`
- `?? tests/postgres/test_foundation_workers.py`
- `?? tests/postgres/test_graph_workers.py`
- `?? tests/postgres/worker_probe.py`
- `?? tests/unit/content_studio/test_contributions.py`
- `?? tests/unit/content_studio/test_draft_revisions.py`
- `?? tests/unit/content_studio/test_experiments.py`
- `?? tests/unit/content_studio/test_impact_tracking.py`
- `?? tests/unit/content_studio/test_series.py`
- `?? tests/unit/content_studio/test_shot_library.py`
- `?? tests/unit/content_studio/test_source_collection.py`
- `?? tests/unit/content_studio/test_source_library.py`
- `?? tests/unit/content_studio/test_video_qa.py`
- `?? tests/unit/iam/test_console_auth.py`
- `?? tests/unit/iam/test_console_permissions.py`
- `?? tests/unit/media/test_catalog.py`
- `?? tests/unit/media/test_download_ticket.py`
- `?? tests/unit/media/test_image_manifest.py`
- `?? tests/unit/media/test_lifecycle.py`
- `?? tests/unit/media/test_media_coordination.py`
- `?? tests/unit/media/test_workspace_references.py`
- `?? tests/unit/operations/test_account_health.py`
- `?? tests/unit/operations/test_browser_recovery.py`
- `?? tests/unit/operations/test_browser_scheduler.py`
- `?? tests/unit/operations/test_business_backup.py`
- `?? tests/unit/operations/test_offline_backup.py`
- `?? tests/unit/operations/test_runtime.py`
- `?? tests/unit/orchestration/test_human_tasks.py`
- `?? tests/unit/orchestration/test_postgres_human_tasks.py`
- `?? tests/unit/orchestration/test_postgres_persistence.py`
- `?? tests/unit/platform_adapter/test_browser_identity.py`
- `?? tests/unit/platform_adapter/test_browser_launch_handoff.py`
- `?? tests/unit/platform_adapter/test_browser_recovery.py`
- `?? tests/unit/platform_adapter/test_browser_visibility.py`
- `?? tests/unit/qa/test_container_runner.py`
- `?? tests/unit/qa/test_cross_locale.py`
- `?? tests/unit/support/test_automatic_reply_store.py`
- `?? tests/unit/support/test_handoff.py`
- `?? tests/unit/support/test_thread_context.py`
- `?? tests/unit/support/test_xhs_inbox_import.py`
- `?? tests/unit/test_browser_capabilities.py`
- `?? tests/unit/test_local_storage.py`
- `?? tests/unit/topic/test_evaluation.py`
- `?? tests/unit/topic/test_grounding.py`
- `?? tests/unit/topic/test_pool.py`
- `?? tests/visual/workspace-baselines/desktop-accounts.png`
- `?? tests/visual/workspace-baselines/desktop-conflict.png`
- `?? tests/visual/workspace-baselines/desktop-content.png`
- `?? tests/visual/workspace-baselines/desktop-editor.png`
- `?? tests/visual/workspace-baselines/desktop-generator.png`
- `?? tests/visual/workspace-baselines/desktop-inbox.png`
- `?? tests/visual/workspace-baselines/desktop-load-error.png`
- `?? tests/visual/workspace-baselines/desktop-overview.png`
- `?? tests/visual/workspace-baselines/desktop-publishing.png`
- `?? tests/visual/workspace-baselines/desktop-review.png`
- `?? tests/visual/workspace-baselines/desktop-settings.png`
- `?? tests/visual/workspace-baselines/desktop-tasks.png`
- `?? tests/visual/workspace-baselines/manifest.json`
- `?? tests/visual/workspace-baselines/mobile-accounts.png`
- `?? tests/visual/workspace-baselines/mobile-conflict.png`
- `?? tests/visual/workspace-baselines/mobile-content.png`
- `?? tests/visual/workspace-baselines/mobile-editor.png`
- `?? tests/visual/workspace-baselines/mobile-generator.png`
- `?? tests/visual/workspace-baselines/mobile-inbox.png`
- `?? tests/visual/workspace-baselines/mobile-load-error.png`
- `?? tests/visual/workspace-baselines/mobile-overview.png`
- `?? tests/visual/workspace-baselines/mobile-publishing.png`
- `?? tests/visual/workspace-baselines/mobile-review.png`
- `?? tests/visual/workspace-baselines/mobile-settings.png`
- `?? tests/visual/workspace-baselines/mobile-tasks.png`

## Repository classification

Classification: `runtime-implementation-detected`.

Formal runtime source was detected under apps/modules/services/src:
- `apps/__init__.py`
- `apps/api/__init__.py`
- `apps/api/__main__.py`
- `apps/api/collaboration.py`
- `apps/api/collaboration_assets/portal.js`
- `apps/api/console_auth.py`
- `apps/api/expansion.py`
- `apps/api/main.py`
- `apps/knowledge-site/scripts/owned_release.py`
- `apps/knowledge-site/scripts/site_page.py`
- `apps/knowledge-site/scripts/site_quality.py`
- `apps/knowledge-site/scripts/site_render.py`
- `apps/knowledge-site/scripts/site_structured_data.py`
- `apps/media_backup.py`
- `apps/media_workspace.py`
- `apps/scheduler/__init__.py`
- `apps/scheduler/__main__.py`
- `apps/scheduler/main.py`
- `apps/scheduler/service.py`
- `apps/web-console/src/assets/account-health.js`
- `apps/web-console/src/assets/account-matrix.js`
- `apps/web-console/src/assets/account-table.js`
- `apps/web-console/src/assets/browser-recovery.js`
- `apps/web-console/src/assets/browser-scheduling.js`
- `apps/web-console/src/assets/collaboration-controls.js`
- `apps/web-console/src/assets/column-performance.js`
- `apps/web-console/src/assets/console-auth.js`
- `apps/web-console/src/assets/content-card.js`
- `apps/web-console/src/assets/content-costs.js`
- `apps/web-console/src/assets/content-editor-page.js`
- `apps/web-console/src/assets/content-extensions.js`
- `apps/web-console/src/assets/content-performance-controls.js`
- `apps/web-console/src/assets/content-quality.js`
- `apps/web-console/src/assets/creative-studio-controls.js`
- `apps/web-console/src/assets/douyin-comment-controls.js`
- `apps/web-console/src/assets/editorial-audit-controls.js`
- `apps/web-console/src/assets/editorial-support-controls.js`
- `apps/web-console/src/assets/impact-tracking.js`
- `apps/web-console/src/assets/inbox-workspace.js`
- `apps/web-console/src/assets/media-workspace.js`
- `apps/web-console/src/assets/owned-site.js`
- `apps/web-console/src/assets/pilot-expansion.js`
- `apps/web-console/src/assets/platform-capabilities.js`
- `apps/web-console/src/assets/production-backlog.js`
- `apps/web-console/src/assets/publish-action-group.js`
- `apps/web-console/src/assets/publishing-experiments.js`
- `apps/web-console/src/assets/publishing-queue-view.js`
- `apps/web-console/src/assets/publishing-queue.js`
- `apps/web-console/src/assets/recording-studio.js`
- `apps/web-console/src/assets/runtime-config.js`
- `apps/web-console/src/assets/source-collection.js`
- `apps/web-console/src/assets/source-library.js`
- `apps/web-console/src/assets/studio-contributions.js`
- `apps/web-console/src/assets/studio-experiments.js`
- `apps/web-console/src/assets/studio-fact-review.js`
- `apps/web-console/src/assets/studio-generation-jobs.js`
- `apps/web-console/src/assets/studio-revisions.js`
- `apps/web-console/src/assets/studio-series.js`
- `apps/web-console/src/assets/terminology-workbench.js`
- `apps/web-console/src/assets/topic-evaluation.js`
- `apps/web-console/src/assets/topic-grounding.js`
- `apps/web-console/src/assets/topic-pool.js`
- `apps/web-console/src/assets/workflow-backup.js`
- `apps/web-console/src/assets/workspace-accessibility.js`
- `apps/web-console/src/assets/workspace-design.js`
- `apps/web-console/src/assets/workspace-image-picker.js`
- `apps/web-console/src/assets/workspace-navigation.js`
- `apps/web-console/src/assets/workspace-render.js`
- `apps/web-console/src/assets/workspace-state.js`
- `apps/web-console/src/assets/xhs-inbox-controls.js`
- `apps/web-console/src/assets/youtube-publish-controls.js`
- `apps/worker/__init__.py`
- `apps/worker/__main__.py`
- `apps/worker/main.py`
- `apps/worker/runtime.py`
- `apps/workspace_services.py`
- `modules/agent/__init__.py`
- `modules/agent/ledger.py`
- `modules/agent/planner.py`
- `modules/agent/qa.py`
- `modules/agent/registry.py`
- `modules/agent/research.py`
- `modules/agent/rights_provenance.py`
- `modules/agent/runner.py`
- `modules/agent/tools.py`
- `modules/agent/transform.py`
- `modules/analytics/__init__.py`
- `modules/analytics/catalog.py`
- `modules/analytics/geo_quality.py`
- `modules/analytics/kpi.py`
- `modules/analytics/observation.py`
- `modules/analytics/service.py`
- `modules/approval/__init__.py`
- `modules/approval/service.py`
- `modules/audit/__init__.py`
- `modules/audit/deletion.py`
- `modules/audit/infrastructure/audit_schema.py`
- `modules/audit/infrastructure/deletion_schema.py`
- `modules/audit/infrastructure/local_recovery.py`
- `modules/audit/recovery.py`
- `modules/audit/service.py`
- `modules/canonical_content/__init__.py`
- `modules/canonical_content/infrastructure/canonical_schema.py`
- `modules/canonical_content/lineage.py`
- `modules/canonical_content/service.py`
- `modules/content_studio/__init__.py`
- `modules/content_studio/audio.py`
- `modules/content_studio/collaboration.py`
- `modules/content_studio/column_performance.py`
- `modules/content_studio/contributions.py`
- `modules/content_studio/costs.py`
- `modules/content_studio/creative.py`
- `modules/content_studio/discovery.py`
- `modules/content_studio/douyin_performance_export.py`
- `modules/content_studio/draft_revisions.py`
- `modules/content_studio/editorial.py`
- `modules/content_studio/experiments.py`
- `modules/content_studio/impact_tracking.py`
- `modules/content_studio/jobs.py`
- `modules/content_studio/motion.py`
- `modules/content_studio/owned_site.py`
- `modules/content_studio/performance.py`
- `modules/content_studio/publishing_experiments.py`
- `modules/content_studio/recording.py`
- `modules/content_studio/series.py`
- `modules/content_studio/service.py`
- `modules/content_studio/shot_library.py`
- `modules/content_studio/source_collection.py`
- `modules/content_studio/source_import.py`
- `modules/content_studio/source_library.py`
- `modules/content_studio/source_ports.py`
- `modules/content_studio/video.py`
- `modules/content_studio/video_qa.py`
- `modules/distribution/__init__.py`
- `modules/distribution/account/__init__.py`
- `modules/distribution/account/service.py`
- `modules/distribution/deadletter.py`
- `modules/distribution/fake.py`
- `modules/distribution/fake_workflow.py`
- `modules/distribution/idempotency.py`
- `modules/distribution/killswitch.py`
- `modules/distribution/manual.py`
- `modules/distribution/matrix.py`
- `modules/distribution/oauth/__init__.py`
- `modules/distribution/oauth/service.py`
- `modules/distribution/package_storage.py`
- `modules/distribution/ports.py`
- `modules/distribution/reconcile.py`
- `modules/distribution/retry.py`
- `modules/distribution/service.py`
- `modules/distribution/vertical.py`
- `modules/distribution/webhook.py`
- `modules/feedback/__init__.py`
- `modules/feedback/core/__init__.py`
- `modules/feedback/core/contracts.py`
- `modules/feedback/core/feedback_action.py`
- `modules/feedback/core/feedback_item.py`
- `modules/feedback/core/feedback_recommendation.py`
- `modules/feedback/core/service.py`
- `modules/feedback/exp/__init__.py`
- `modules/feedback/exp/service.py`
- `modules/feedback/live/__init__.py`
- `modules/feedback/live/ports.py`
- `modules/feedback/live/service.py`
- `modules/geo_content/__init__.py`
- `modules/geo_content/fixtures.py`
- `modules/geo_content/runs.py`
- `modules/geo_content/sampling.py`
- `modules/geo_content/service.py`
- `modules/geo_region/__init__.py`
- `modules/geo_region/policy.py`
- `modules/geo_region/service.py`
- `modules/iam/__init__.py`
- `modules/iam/application/__init__.py`
- `modules/iam/application/service.py`
- `modules/iam/domain/__init__.py`
- `modules/iam/domain/console_permissions.py`
- `modules/iam/domain/models.py`
- `modules/iam/infrastructure/__init__.py`
- `modules/iam/infrastructure/console_auth.py`
- `modules/knowledge/__init__.py`
- `modules/knowledge/core_service.py`
- `modules/knowledge/infrastructure/knowledge_schema.py`
- `modules/knowledge/service.py`
- `modules/media/__init__.py`
- `modules/media/catalog.py`
- `modules/media/download_ticket.py`
- `modules/media/image_manifest.py`
- `modules/media/local_demo_generator.py`
- `modules/media/media_asset_lineage_service.py`
- `modules/media/media_content_qa_service.py`
- `modules/media/media_qa_service.py`
- `modules/media/output_spec_service.py`
- `modules/media/render_retry_service.py`
- `modules/media/render_service.py`
- `modules/media/script_service.py`
- `modules/media/storyboard_service.py`
- `modules/media/subtitle_service.py`
- `modules/media/visual_asset_service.py`
- `modules/media/workspace_references.py`
- `modules/model_gateway/__init__.py`
- `modules/model_gateway/approved_provider.py`
- `modules/model_gateway/budget.py`
- `modules/model_gateway/console_provider.py`
- `modules/model_gateway/service.py`
- `modules/operations/__init__.py`
- `modules/operations/account_health.py`
- `modules/operations/approvals.py`
- `modules/operations/browser_recovery.py`
- `modules/operations/browser_scheduler.py`
- `modules/operations/business_backup.py`
- `modules/operations/capabilities.py`
- `modules/operations/content_queue.py`
- `modules/operations/expansion.py`
- `modules/operations/offline_backup.py`
- `modules/operations/pilot.py`
- `modules/operations/policy.py`
- `modules/operations/runtime.py`
- `modules/platforms/__init__.py`
- `modules/platforms/delivery.py`
- `modules/platforms/receipts.py`
- `modules/platforms/reconciliation.py`
- `modules/platforms/routing.py`
- `modules/policy/__init__.py`
- `modules/policy/expiry.py`
- `modules/policy/gate.py`
- `modules/production/__init__.py`
- `modules/production/infrastructure/__init__.py`
- `modules/production/infrastructure/variant_schema.py`
- `modules/production/region_rules.py`
- `modules/production/service.py`
- `modules/production/terminology.py`
- `modules/production/variant_store.py`
- `modules/provenance/__init__.py`
- `modules/provenance/guard.py`
- `modules/provenance/infrastructure/rights_guard_schema.py`
- `modules/provenance/infrastructure/rights_schema.py`
- `modules/provenance/infrastructure/source_schema.py`
- `modules/provenance/rights.py`
- `modules/provenance/source.py`
- `modules/qa/__init__.py`
- `modules/qa/advanced.py`
- `modules/qa/container_runner.py`
- `modules/qa/cross_locale.py`
- `modules/qa/sandbox.py`
- `modules/qa/service.py`
- `modules/support/__init__.py`
- `modules/support/automatic_reply_store.py`
- `modules/support/browser_reply_guard.py`
- `modules/support/browser_reply_store.py`
- `modules/support/context.py`
- `modules/support/handoff.py`
- `modules/support/knowledge_evidence.py`
- `modules/support/local_reply_generator.py`
- `modules/support/ports/authorization.py`
- `modules/support/ports/reply_generation.py`
- `modules/support/reply_service.py`
- `modules/support/reply_style.py`
- `modules/support/service.py`
- `modules/topic/__init__.py`
- `modules/topic/brief.py`
- `modules/topic/calendar.py`
- `modules/topic/evaluation.py`
- `modules/topic/grounding.py`
- `modules/topic/infrastructure/brief_schema.py`
- `modules/topic/infrastructure/calendar_schema.py`
- `modules/topic/infrastructure/opportunity_schema.py`
- `modules/topic/infrastructure/signal_schema.py`
- `modules/topic/infrastructure/taxonomy_schema.py`
- `modules/topic/opportunity.py`
- `modules/topic/pool.py`
- `modules/topic/ports/grounding.py`
- `modules/topic/service.py`
- `modules/topic/signal.py`
- `modules/workflow/__init__.py`
- `modules/workflow/dispatcher.py`
- `modules/workflow/service.py`

## Compatibility strategy

- Continue from the frozen modular-monolith and LangGraph/LangChain boundaries in ADR-001.
- Extend existing contracts and migrations with new versions; do not replace or rewrite accepted baselines.
- Preserve current checks, tests, task IDs, synthetic-only policy, and account-free delivery constraints.
- Treat any later runtime implementation as existing user work and integrate through declared ports and module boundaries.

## Do-not-overwrite paths

- `AI跨境技术内容自动化工作流开发清单*.md` — human plan and task ordering.
- `docs/adr/`, `docs/governance/`, `docs/task-registry.yaml`, `docs/tasks/` — accepted decisions and task state.
- `packages/contracts/` — machine-readable contracts; changes require compatible versions and tests.
- `packages/db/migrations/versions/` — append-only versioned migrations; never rewrite accepted revisions.
- `adapters/platforms/`, `deploy/environments/prod/`, `secrets/`, `**/*.pem`, `**/*secret*.json`, `**/*token*.json` — forbidden for FOUND-000.

## Scanned files

| Path | Size | Content evidence |
|---|---:|---|
| `.ci-artifacts/artifact-attestation.json` | 260 | `sha256:40606eeb38033564e4ed3a3c7db3ea569b438ab5dda1f61d1291d87a24329afd` |
| `.ci-artifacts/sbom.cdx.json` | 2978 | `sha256:efd8dbb0be0a3b93a15918a28a4f201c2ef7eb1876f6b5e9b44cf7f6ef39ac5e` |
| `.ci-artifacts/scan-report.json` | 139 | `sha256:d373626b817f57596ce45f22812a5eadcf0eaed18c038757e65b52c9ea1dbe58` |
| `.github/workflows/ci.yml` | 3260 | `sha256:e6ce38893058a70b9c57f96f42ac63ab8ec3de3f0fad709bf93647d858f0e707` |
| `.gitignore` | 115 | `sha256:1cb21f51d97101ec35fa1a6fda33ba21da12a336ed6e3967ba894d683a1d1726` |
| `AGENTS.md` | 2204 | `sha256:b468fb94f6bd29bbae8ce7b9973c0502feae22e580e06cdf007e26b3b58b6ce5` |
| `AI跨境技术内容自动化工作流开发清单_LangGraph_V3.md` | 16550 | `sha256:69b0456e3ddb232b6a4ce4f33cf8505b791b390c9a9fbffc1a9516c632d0e59c` |
| `AI跨境技术内容自动化工作流开发清单_审计与优化版.md` | 178643 | `sha256:779643afe11e18fc62beae09576f2df517675349a02b78129ec42aecfdf7ed87` |
| `CODEOWNERS` | 514 | `sha256:152da1963e31d07517b9c4cafaa9b8b497111d7c9df309345a96f9c63e7c0052` |
| `CONTRIBUTING.md` | 2036 | `sha256:0621ce2d1d50a30c19d34d3ebf62b763ca80abe0dcaf4d348998b98d8a265469` |
| `README.md` | 15595 | `sha256:2c8bf8971a7d1160ca1cff1a7e235737114deee0f387619e6fe4bfa4bf8e3328` |
| `adapters/contract/README.md` | 275 | `sha256:4ff153566dfec036aa7e80ee022c5c4ac7e0581b30cb93bffadf877940a3d27c` |
| `adapters/douyin/__init__.py` | 58 | `sha256:c8299a8a76fdd233640f776248e8f0560a60e82a1652cd1d39d155f8b1e00e49` |
| `adapters/douyin/comment_jobs.py` | 5898 | `sha256:1307ed8d0bca53d8c7ff8ed0690e396c5ce590a54b31e88aa10ce683864ab8bf` |
| `adapters/douyin/inbox.py` | 6699 | `sha256:6cfa60cdb219295d9877371e50cc522a4de08488b9d1d5cafaed1514c450fdfe` |
| `adapters/fake/README.md` | 283 | `sha256:ba31e050c12680d184143138f37e6095db03bef747afb09483d946f3e39c5ab3` |
| `adapters/fake/__init__.py` | 181 | `sha256:700998fe8f70d81fee803803aac25cd0b3b325b390f237056325331fd826364c` |
| `adapters/fake/official_server.py` | 13806 | `sha256:c5441c384b29dc36bf5b5893b24232007b45b382e183f9accb044e95d724ca91` |
| `adapters/manual/README.md` | 273 | `sha256:d59bef0fc5f4a9cc268df05437b9ce4ee8f4242ecca67fee326bb5e4e7b87195` |
| `adapters/platform_browser/__init__.py` | 689 | `sha256:440133dac031677ec4d8a3084dce93b1898cead5b4e6bf7294335c78ee961e94` |
| `adapters/platform_browser/identity.py` | 5097 | `sha256:01653f187052374efcf322e088ee737de694d2390bf73b431f09b512c68276c0` |
| `adapters/platform_browser/operator.py` | 18129 | `sha256:4bb15d7df58ccfb7ddf1972b23b764bc9e0c712f2099f1d2853b1e93d89bd197` |
| `adapters/platform_browser/profiles.py` | 9027 | `sha256:42a2f9bde8d04b1f9506d889a9b58d8f89d47bc49a05800118c62590f82acab5` |
| `adapters/platform_browser/reservations.py` | 9818 | `sha256:cf9c5ba0a0590017cdf7eefd9aea91cc0537972ccd7f48fdd389fb6ebb9bd873` |
| `adapters/platform_browser/reservations_v2.sql` | 304 | `sha256:d7a347f725a078c7d30dfd423c04388f5e7ad79332ea9cd06d09e887ba247061` |
| `adapters/platform_browser/state.py` | 2322 | `sha256:4751bd7397d64797b8f47c6ba77e0b19bd76190c04055c515c7924155722a7a6` |
| `adapters/platform_browser/visibility.py` | 1064 | `sha256:ab74bd38eef1d82279e0e878cde909c8f0e2f7d5f1c31fd96e8b6cddf1abb64f` |
| `adapters/platform_browser/youtube.py` | 9275 | `sha256:511404fa3ac0abe821ae5df26a860f2686dbaed753e5b029f5dc747422fb317a` |
| `adapters/xiaohongshu/__init__.py` | 75 | `sha256:bf99d42faa7c125384db75b10d0f90c78a4f212c45b18eb9df7d94f0aee7f39c` |
| `adapters/xiaohongshu/browser.py` | 14072 | `sha256:ba3bf46eeb08f20b7bd2b71abc9d55cf32651fedcfad6104378053c641cd0395` |
| `adapters/xiaohongshu/inbox.py` | 5057 | `sha256:8892f4428a140a81fad6f35d7a7ef20fc5d6b855085dad30f17c682579e82bc0` |
| `adapters/xiaohongshu/operator.py` | 13158 | `sha256:c226c5f62e8e06e7be7a39ed33106991e27dead93775fb7deb40dc321cbf2238` |
| `adapters/xiaohongshu/session.py` | 6102 | `sha256:ba7bb0462ab9bac8aae3f8ac6ffe5546e8492db07dd51d7f50e4268b1130a7b3` |
| `alembic.ini` | 576 | `sha256:43cb71b556fae313d03aea59033aab50e46b03d00c5e6857bfd90a920b508247` |
| `apps/__init__.py` | 62 | `sha256:1cdc47f24c4d8980cd92e816bb63a156ef30cad06aa12d1af84d407bb740c579` |
| `apps/api/README.md` | 446 | `sha256:00ee4c3fb0d3bdf46ad5086e7ebd73e9b2da477d860283c09b90cbfb92c0ba51` |
| `apps/api/__init__.py` | 32 | `sha256:28c766504a198d3c17832b792c4924608f4a4fda643c7c3a22f440390f761ba5` |
| `apps/api/__main__.py` | 161 | `sha256:bae5b4c98263891c73bb5a0ac56635e07eab1321074660c1b1b94dcfffb55ffc` |
| `apps/api/collaboration.py` | 8336 | `sha256:04f48bf8716247c65fadc725b03a5311b5b4503af6450f4f2361f65d8368b737` |
| `apps/api/collaboration_assets/index.html` | 1698 | `sha256:63e1ad4a49b2976c022a221761bfe9d84d972b11e122121c0b659813fe89948a` |
| `apps/api/collaboration_assets/portal.css` | 1437 | `sha256:171519dcd49efae1c25dc8e1a6a6fed58b78cee30426faab82701dbc9a70ef2c` |
| `apps/api/collaboration_assets/portal.js` | 5076 | `sha256:d378df61ac13d159aa9716a677c91344f51d7d41a9f9289c3cf9627c591697e6` |
| `apps/api/console_auth.py` | 8137 | `sha256:c88a319fddb5e7847bea14e22ffcc8395e7978a17f795383afcf5c2225c382c9` |
| `apps/api/expansion.py` | 10885 | `sha256:a1f14249407daab9eaa9ef5262bd5061fcde4087110fd7d8df661513c547d561` |
| `apps/api/main.py` | 380023 | `sha256:5521fe33510a4d8f95fcf3610b37dd12a1bfbca3d30948b55e32325758fd54a3` |
| `apps/knowledge-site/README.md` | 3532 | `sha256:479782bba907e35d8c88e07311ca8fdcd87718a1154ce7d725952a8f0cb7f9ff` |
| `apps/knowledge-site/package.json` | 170 | `sha256:32d859006b73671808cad8fd910f1db1532d65e8b5a9fd6e1f13f07d0f960238` |
| `apps/knowledge-site/pnpm-lock.yaml` | 114 | `sha256:17c814b167307942d3609c7b9d916ceddb85839573ab39baa114e30edb132a1a` |
| `apps/knowledge-site/scripts/build.mjs` | 860 | `sha256:735c2a8c08f435a9cb4f16ef081542c0977a3d2e09549a1ee3c557ba22ccd65a` |
| `apps/knowledge-site/scripts/owned_release.py` | 7093 | `sha256:b9d09febc84ce12594f7d7f6e35ee6c869925abc98130e492e24f7f1a804b7f0` |
| `apps/knowledge-site/scripts/site_page.py` | 31190 | `sha256:54ea3bf84fc6d6c9bcf7b12e3f93ed44ddfd44827e0f60f12aa77a2d9cc41ca6` |
| `apps/knowledge-site/scripts/site_quality.py` | 50486 | `sha256:c3aeec17e3a0c2b357f943a5fa0a11a8b6d3736098ed8fd5d6b2996a54b5bb78` |
| `apps/knowledge-site/scripts/site_render.py` | 48064 | `sha256:fd8f65b7c510b1ef16dc22519fdfa66699d7f60f122bbae18bb7c72b949c223b` |
| `apps/knowledge-site/scripts/site_structured_data.py` | 32831 | `sha256:edc2874ece017df2be2a4d2505c0bde7975be9597e55ee0fbb6ba0e7108311a4` |
| `apps/knowledge-site/src/index.html` | 412 | `sha256:75b0e83fe627a49371d8050db18bcadeb76c67d93b963be5ac39d91fc06639f0` |
| `apps/knowledge-site/src/site.css` | 1258 | `sha256:c1d5762f7567749113717435d2e0d7954f66fa7dd6ee4cfae1d2f12ed70468b2` |
| `apps/media_backup.py` | 32254 | `sha256:3be7ab9f94381fb6c65b5c86c76d1160318575249012403e4d6c559cf5636bdf` |
| `apps/media_workspace.py` | 21576 | `sha256:6ad09c24a0038712320df80f4a75a706a4d2ee0b78ee31342bb1c61d4b1c9751` |
| `apps/scheduler/README.md` | 337 | `sha256:35a8a2eabef86bbeedf774dc76938e140a81457fd28fce3ec40534441ca7ebe7` |
| `apps/scheduler/__init__.py` | 215 | `sha256:255f64be0f69b8e38854eb1927317e0acbcd4a3c7bfc378f710b99352d34714b` |
| `apps/scheduler/__main__.py` | 81 | `sha256:954eaddc192523ee47f44769ae571e58baf451c0e67d752edd3874b6393600d0` |
| `apps/scheduler/main.py` | 1397 | `sha256:6698cebfe15b06e90e8fb9143eb61c82783f2bb75c3b532fb82d78a0e9fe0235` |
| `apps/scheduler/service.py` | 13686 | `sha256:695f51c7d8571bcfd708a23679f747c01b64d25041bd174b5787beafeee3d8c3` |
| `apps/web-console/.gitignore` | 32 | `sha256:825137c1d763dfd1e1dd53a262dc3f598788391360823d14be0e5d3fde87871c` |
| `apps/web-console/.openai/hosting.json` | 106 | `sha256:4c4a860d7dfe034e7b89c01cde829b5b2f4f430ce991963e03682aed3c255839` |
| `apps/web-console/README.md` | 379 | `sha256:a34c9005c8272c85ffa90e5f0100ca754d18f5ef19eea0c72337a4642a609e04` |
| `apps/web-console/package.json` | 167 | `sha256:9b5d3d2153ac4164c691902f80b75a3911a4be54f82b3579b9f6f39e078f3066` |
| `apps/web-console/pnpm-lock.yaml` | 114 | `sha256:17c814b167307942d3609c7b9d916ceddb85839573ab39baa114e30edb132a1a` |
| `apps/web-console/scripts/build.mjs` | 938 | `sha256:0ce2154cb920ce87e8137c6eeb58c4eefb4d04b65c71a65112fda3baeeba0b2d` |
| `apps/web-console/src/assets/account-health.css` | 2030 | `sha256:a908bbbbc8859fe309b0cf5776c2f0f0d97968a82101a5e169e9e7fbabc095e5` |
| `apps/web-console/src/assets/account-health.js` | 5714 | `sha256:4af4d8baa7d33ab60b5b75914aade5f1d34a79ed60a492d54f6759f74747ae33` |
| `apps/web-console/src/assets/account-matrix.js` | 7063 | `sha256:86dbcff50cf0eda1b2a227d938f8473e3435f6adaa8cbc400030c869d7be7f67` |
| `apps/web-console/src/assets/account-table.js` | 13639 | `sha256:64b7e9d73f567a79ea65162b470eed03ee3fc7f432b760739f732794354f6a76` |
| `apps/web-console/src/assets/browser-recovery.css` | 1809 | `sha256:3e01617df508b14d81c68d1ccc5974e846df70328d04cbc44145af8de2ffa8c7` |
| `apps/web-console/src/assets/browser-recovery.js` | 4174 | `sha256:4da70bb9364d292b2533c4a5d0720c8174dc091f2a78479ab31f396b6489a548` |
| `apps/web-console/src/assets/browser-scheduling.css` | 1009 | `sha256:d90c085f17ffd5afcd95707b9962e4576286cec8d371d1d8abbc9769622d8364` |
| `apps/web-console/src/assets/browser-scheduling.js` | 9507 | `sha256:7b101661a7bad7821d7b4a385f2accf31bdb0db9211f43cdfca7177b50e68feb` |
| `apps/web-console/src/assets/collaboration-controls.js` | 10534 | `sha256:930f85fc834c895496dc1ba78ca0c1d52a4234dfa3338b5dbfa7a76699c869f3` |
| `apps/web-console/src/assets/column-performance.js` | 7211 | `sha256:a759b75f862f20a14ec8de13b7c2f7b68a6a10fad03bd92dc822ecc1451c744c` |
| `apps/web-console/src/assets/console-auth.css` | 2446 | `sha256:6a04b579fce77a6e5147a15f29600169c60dc0140349daee9976f0517d148dc5` |
| `apps/web-console/src/assets/console-auth.js` | 8419 | `sha256:63c470ec4a37c2752eb2faae5c9a57820c0aa63595b158bf1dad414a616857f0` |
| `apps/web-console/src/assets/console-refinements.css` | 2171 | `sha256:ae129b11235a9d0ef491b876a98cd112ed35a32f649d325a1d736e16435f87fd` |
| `apps/web-console/src/assets/content-card.js` | 2611 | `sha256:fe1b6892cbcb7534fcac46106a4c91c002ade9064adfee893be18df87ab2926d` |
| `apps/web-console/src/assets/content-components.css` | 4613 | `sha256:8afe0a862fea98018a44310b52ce09c092da5df1e3251181a55860d7f1ed17d9` |
| `apps/web-console/src/assets/content-costs.js` | 7947 | `sha256:bcabb557cec0b3ee22c8930b298e81af41615aa99a0259e09a6623b756d2d3e6` |
| `apps/web-console/src/assets/content-editor-page.js` | 8820 | `sha256:97cd35441831101b6c0d754a469912b31115e0a24265b6bb47155b438923d95d` |
| `apps/web-console/src/assets/content-extensions.js` | 4863 | `sha256:2ff1eb6582b6a70e8de374521f96512d02179fa1d382ed32cf2dcf353d2dde5d` |
| `apps/web-console/src/assets/content-performance-controls.js` | 18091 | `sha256:565366dd5ffefccd292ac98b25f86db8fe907194b4a5186b549316c858d26dbc` |
| `apps/web-console/src/assets/content-quality.js` | 3723 | `sha256:1911caa649e6bcda7b0820a03f6b7364e8bdf9705ddfbe1c3da7d6a778dfa950` |
| `apps/web-console/src/assets/creative-studio-controls.js` | 40013 | `sha256:203fccc608cc7acbca8c58c932ca5b579b4a92b4d255e1a9bdc15c79588e813f` |
| `apps/web-console/src/assets/design-tokens.css` | 3113 | `redacted:credential-name-marker; metadata-only` |
| `apps/web-console/src/assets/douyin-comment-controls.js` | 9980 | `sha256:c19724ded3b9befe0bb9d2a3e65477efc25b9e57164c2be4842a10f5a046e613` |
| `apps/web-console/src/assets/editorial-audit-controls.js` | 3150 | `sha256:7d583eb94f2e03ce15edd738c623c8a5a54295e44f2a83b9b544aa9072a5dc9d` |
| `apps/web-console/src/assets/editorial-support-controls.js` | 25840 | `sha256:345d5f02611a5f757de14cd0e4ded69f5be9fcc85d7cb0f7207836ec5af7ab2b` |
| `apps/web-console/src/assets/imagegen-manifest.json` | 10293 | `sha256:9c5b42d5349739c6984afe330c081e5f7d75fb00e1b3f8bdfcb30c28d7ac7ef6` |
| `apps/web-console/src/assets/impact-tracking.css` | 7237 | `sha256:37a19aa7d5fac8bb22d2b6cdc0597ebaf3dd4f704744067fcbd191b2685a6df5` |
| `apps/web-console/src/assets/impact-tracking.js` | 16272 | `sha256:e980e8d76beed33375530a99cdc2ce1109345a31a337619ea0639eddc9c88525` |
| `apps/web-console/src/assets/inbox-workspace.js` | 2677 | `sha256:8536427e54b56b80357c148c82e4e78d88c28c1c979d1e8d97b763eb69ca0976` |
| `apps/web-console/src/assets/jev-business-pilot-documentary-v1.png` | 1929735 | `sha256:5fd4ee328ef0145abfde19a21241ea9a7023a3bc2694c62ed379dd6df1a60131` |
| `apps/web-console/src/assets/jev-decision-cover.png` | 1706319 | `sha256:9aba3067a4c95bdd0bd6b8679f1dd7f92e55b0520a69d7d6508e47b2fd467cd9` |
| `apps/web-console/src/assets/jev-decision-motion-v3.html` | 9200 | `sha256:eb5abcb10ed2c218eee76b1045ce652a1eaa61e673d5246b85ed15e0ffdd1fa5` |
| `apps/web-console/src/assets/jev-decision-motion.html` | 8877 | `sha256:e9f25eb9cc13ec75e228ce6dd21bd8141e69e2822152c7ab5605e805278a9f18` |
| `apps/web-console/src/assets/jev-routing-comic-portrait-v1.png` | 2688248 | `sha256:db0b3c81e88b6f5de1b06a9317dea8bf27df089abd2ad4d84cd255c8ff36e2fd` |
| `apps/web-console/src/assets/jev-type-vs-decision-paper-v1.png` | 2330214 | `sha256:feb48e976c41d90bae8d874bf1fcd58fd54c9d836291146681ae84cddb529c5b` |
| `apps/web-console/src/assets/media-workspace.css` | 1623 | `sha256:775011312d9be1f267e9ac1071064f9ba5a60d86bb4ec2576df543ad6dd52410` |
| `apps/web-console/src/assets/media-workspace.js` | 16221 | `sha256:d4dd9ecab9cbee136dafcbbf608ce453a64eecc84ff46e9a84027c7994bef30e` |
| `apps/web-console/src/assets/motion-continuous-storyboard.html` | 10681 | `sha256:c038deacedf74dc69a2e6a25043c540fd4b8aec008e3aa80e88ee9ca5035929d` |
| `apps/web-console/src/assets/motion-storyboard.html` | 5053 | `sha256:02e046cc66dbf0f1e4182ada19d1e6b5efac5971eec4105715bf166e1887f3be` |
| `apps/web-console/src/assets/owned-site.js` | 8811 | `sha256:5f4c026bc68e962995a1de39336c36836a12671301b0091c6363a97d62cbaf84` |
| `apps/web-console/src/assets/pilot-expansion.js` | 12488 | `sha256:8259f74f1b4de8aafb915de94730832b27ffef08e232aee08a6a393e6755ef62` |
| `apps/web-console/src/assets/platform-capabilities.css` | 1892 | `sha256:e52f8ec311db290c658f752bdbfa3bd08bb428717206f1b1a5ffa69745b572a2` |
| `apps/web-console/src/assets/platform-capabilities.js` | 6003 | `sha256:a4e56d7b12b4c6ac8fabf06e0aad72ab02919c3f16917aef86d5e7414dffc318` |
| `apps/web-console/src/assets/product-finish.css` | 9962 | `sha256:9db1e21d980e9ec783f04e838425286225a22d5a64333284c3c7512925f0ab36` |
| `apps/web-console/src/assets/production-backlog.js` | 3478 | `sha256:fc69b2f92e3ecffde12e39e2d3a38192999897dc5e35484a6bccd2df05b5fc05` |
| `apps/web-console/src/assets/publish-action-group.js` | 1665 | `sha256:2bfac706893822e7706d06882236d4ebe63d23553e18a17646d8e9bfc051b6fb` |
| `apps/web-console/src/assets/publishing-experiments.js` | 14378 | `sha256:06e0d8ba623103b8225d1a1625aad21f8d578a8b13740a94d96f69fa223db850` |
| `apps/web-console/src/assets/publishing-queue-view.js` | 12761 | `sha256:35d0b53c1dba2d9acf818806854088c3cba2d44632a74cc8177cacce309ae811` |
| `apps/web-console/src/assets/publishing-queue.js` | 7178 | `sha256:0eedd86e2a00022d40e07f4894352403c4e00b0e2f02de40f7c3a6c42cf6da51` |
| `apps/web-console/src/assets/rag-evaluation-cover.png` | 2027169 | `sha256:b53fcc3d210db9b620c206d87caac36cfeb219748f07fc6083ec68e9bc749489` |
| `apps/web-console/src/assets/rag-evaluation-field-note-landscape.png` | 1773536 | `sha256:a8ae6de09358fbd2e837dfb1fa423c0d04588bf9d9708436a7316052599af301` |
| `apps/web-console/src/assets/rag-knowledge-evaluation-cover-web.jpg` | 168121 | `sha256:14297c518451333fc5536157138162e3bb12280fbc42e80c07f912b8bcc09b93` |
| `apps/web-console/src/assets/rag-knowledge-evaluation-cover.png` | 1963098 | `sha256:d1ca9639907041580595c0515682c1a0855136cb9f2bc17e7380af42f2f93d48` |
| `apps/web-console/src/assets/rag-retrieval-traceability-portrait.png` | 1781681 | `sha256:495586b6d1b0837faa04880d6288c143f1df1c46123a76138fbccd5c9d77ecb4` |
| `apps/web-console/src/assets/rag-topk-retrieval-observability-landscape.png` | 1674766 | `sha256:6fb1fb9b7f6716a3344864e0f1fd5f5b0ca8c53abf684f7d2d6fd68f2ea5cd69` |
| `apps/web-console/src/assets/recording-studio.js` | 8523 | `sha256:f0b8975124c409a1b7f1d6c753e9bf94d6d588434a7f95e27368549a6862f76c` |
| `apps/web-console/src/assets/runtime-config.js` | 198 | `sha256:6a8ba978f481cb44d72c359c25fcff6fd2797eafe8b09f754ddfca6e832a7f1c` |
| `apps/web-console/src/assets/source-collection.css` | 5486 | `sha256:b29fff2b1f73f11e20d94536df4460dac3415865e8672cc49bbd823881a7f215` |
| `apps/web-console/src/assets/source-collection.js` | 14487 | `sha256:4a772798e589c3a40d030ec9086f6a6a73eb760a2912c5cc3602c5c94ce7f16c` |
| `apps/web-console/src/assets/source-library.css` | 3745 | `sha256:bb2b1d42aa04fdf983c253cf8af37e5be315d3dec3c1e91f654ebdcedea98f5e` |
| `apps/web-console/src/assets/source-library.js` | 21472 | `sha256:ee90935172bd10a5d152342e7c90f3b10db873026abecf92c17f2ebca8a74b7d` |
| `apps/web-console/src/assets/studio-contributions.js` | 10819 | `sha256:aa82795a2d1aa65f848aa15fd669969ac8063c9811f16c8d8c0eeca5b7f5a91c` |
| `apps/web-console/src/assets/studio-experiments.js` | 13842 | `sha256:892ac67fb912989e3a53d79105d735c5eb8f48508d4aded02cdcc9cdfe667b33` |
| `apps/web-console/src/assets/studio-fact-review.js` | 4114 | `sha256:bf887ad0e315191b39d0fbd5939e24bfe8e68a3c11dd9d260e309f3200b30072` |
| `apps/web-console/src/assets/studio-generation-jobs.js` | 5874 | `sha256:6e3b5ff392e2288748c2118e6d6250e2bfb3b9da2f99cd3adb42711d66a1db84` |
| `apps/web-console/src/assets/studio-revisions.css` | 2837 | `sha256:e08adb61ef6cbf5149fd47a7a72fb4dc1beb84f23864bbde6f2ad4f9a24eb8aa` |
| `apps/web-console/src/assets/studio-revisions.js` | 4942 | `sha256:f20c0e4907df73bcbd0364d1d490096b9c1766d04bff839577233718e68749f7` |
| `apps/web-console/src/assets/studio-series.css` | 5439 | `sha256:468bcd86ddf3204c440f07704c176e58cceabf9c5a84fd53eecd39d4477cf503` |
| `apps/web-console/src/assets/studio-series.js` | 23297 | `sha256:3b77f94a0bb660b21aee358d53bfb0f53b4cecbec9f5f1a1b7154f2c2c952003` |
| `apps/web-console/src/assets/support-knowledge.css` | 1232 | `sha256:7c8c0f17ba3b28b56319b4402b5f3f7b40819bf94f911dc13b6706d917b23c5b` |
| `apps/web-console/src/assets/terminology-workbench.css` | 3602 | `sha256:0a2f65e092258a91c093fcfe905e743378be88b4d42875f031ed6f75fae8af7e` |
| `apps/web-console/src/assets/terminology-workbench.js` | 10541 | `sha256:3411dc620abd8628914b2ab7f6a16d4a4b42635c24970b23a725185e7cec18f3` |
| `apps/web-console/src/assets/topic-evaluation.css` | 6913 | `sha256:67ee6319ae61962e7fb0a8ffbf73d69cf1d48ca6d642a5d3a8f2401bb30b6cdb` |
| `apps/web-console/src/assets/topic-evaluation.js` | 14109 | `sha256:f5116bbb98f3ee95783fd2cf47fb2ce569be0e86955410f4fe66f4b0a2b8e8b2` |
| `apps/web-console/src/assets/topic-grounding.css` | 7420 | `sha256:3f3505aeb54fdfd0039fa0d94a1831ffa3808c9163cd131924c2e05de87a60f5` |
| `apps/web-console/src/assets/topic-grounding.js` | 20822 | `sha256:516e0653d291a6368005f2dbcd82cb1ce4d7766408179e51c54b15f6222680b0` |
| `apps/web-console/src/assets/topic-pool.css` | 6223 | `sha256:ca561a1f9905c87b4862d8255fab4c1a62075f0352bcae77ddbd59d5c092af4c` |
| `apps/web-console/src/assets/topic-pool.js` | 15857 | `sha256:54c026c6f06653175aada8a62282228967652fb36abc65aa4678772e4ea91db4` |
| `apps/web-console/src/assets/workflow-backup.js` | 1523 | `sha256:ae6d97e72145d619fd401ed684f7b31043f79bd3f354f3ed3246289770106da5` |
| `apps/web-console/src/assets/workspace-accessibility.css` | 2984 | `sha256:31de29b00071c000728a9bd78c62aa0e51d91e731048c8065d3db22774b1791d` |
| `apps/web-console/src/assets/workspace-accessibility.js` | 6849 | `sha256:fe6e905bb5d782d2ecbb552aad7e17335580f296db7010390164bf78604b5354` |
| `apps/web-console/src/assets/workspace-design.css` | 60865 | `sha256:a200fdcb8a45dfa7180e58403ec6a879a53e1d33c212e636ba9798878d8b6026` |
| `apps/web-console/src/assets/workspace-design.js` | 27664 | `sha256:bf2c59de242325fb206366295c69e0fc1639213b4dfdcf503ba7259fc2da0842` |
| `apps/web-console/src/assets/workspace-image-picker.js` | 2572 | `sha256:df39e2f7445ba6b5418891f1db05527d66fcc5fcf31a3ac4a6d48e901da4d977` |
| `apps/web-console/src/assets/workspace-navigation.css` | 4375 | `sha256:8eae2d07749dce9ccd8f8fe82dbdf376dce85f519aed0bf7526b451cb2bb5432` |
| `apps/web-console/src/assets/workspace-navigation.js` | 7717 | `sha256:56bfc843af70e37510e912acf97e8fa3755c6cc4f17f948115fd4efc4c53d80c` |
| `apps/web-console/src/assets/workspace-render.js` | 1894 | `sha256:a4a8195a15b3aed45c444cd5904540c984da5c364c9cb9443ddcc4ad631dab1b` |
| `apps/web-console/src/assets/workspace-state.css` | 2922 | `sha256:64e9becf77068a6c937030553c0f6ed6b6047591a8286e5f3bc53ac5e7748f5b` |
| `apps/web-console/src/assets/workspace-state.js` | 17743 | `sha256:c7118ad9ce075bfc09df48f160d15084db4851982cd5aae3e4f9cb3216d605cd` |
| `apps/web-console/src/assets/xhs-inbox-controls.js` | 2827 | `sha256:f631b95696fb8f557968813eabffa77127bd8f3ec747f6da381267c41a50cda7` |
| `apps/web-console/src/assets/youtube-publish-controls.js` | 3796 | `sha256:91f63d4b00f89db72c28c867d14d7ced3a9aa3eff8210c1c1386c75044931ca2` |
| `apps/web-console/src/index.html` | 443633 | `sha256:eb0c3bc82f2c4f8e49fdfb75aecbf3d02ea2f2b4231c1fc519f1abdb786ea480` |
| `apps/worker/README.md` | 843 | `sha256:585eb3815e3271923e72d2c66325ce36be5af3c66135774cb734008315742021` |
| `apps/worker/__init__.py` | 31 | `sha256:53da4abf7d557e2589aa76efd85c921469f44127a4035ec9f6c2f6361484ee76` |
| `apps/worker/__main__.py` | 81 | `sha256:954eaddc192523ee47f44769ae571e58baf451c0e67d752edd3874b6393600d0` |
| `apps/worker/main.py` | 2775 | `sha256:f596466c5db912331cca5fd1da0311c8ee2b51723df3b1e4dbd84903e927db40` |
| `apps/worker/runtime.py` | 12822 | `sha256:45c00ca8c7932ae64c88f3d6e2b67638ebc9995a85af15ff8eb77644d9a99fa5` |
| `apps/workspace_services.py` | 1411 | `sha256:ad2659c5adaa6bd95d430f453b55ce81ac63ec1670e4907eec554254e2917bd3` |
| `ci/tooling.lock` | 146 | `sha256:da351a667e980b99e2db75222fba85219e1586b5eead3632c157654b57118a4c` |
| `deploy/environments/dev/README.md` | 426 | `sha256:ddc7937f7e1ebac0e109e5dd7baabe0eb7434e7a705e8804e4c6c18320ba6d09` |
| `deploy/environments/dev/database.env.example` | 231 | `sha256:d33e702880ebb9eec8d8dabd0d3bfd982be989f6744cc1816cbb5481e6bcdf9b` |
| `deploy/environments/dev/storage.env.example` | 288 | `sha256:34db95442e0cf520c8f3db39943bb254c33d5d83d86af7c878977b67e40d38bf` |
| `deploy/environments/dev/task-queue.env.example` | 163 | `sha256:72d9e4fe9d75e3e89b49327bbb643cec7432953b40d98d2e48238a83839ad950` |
| `deploy/environments/staging/README.md` | 407 | `sha256:2bbfffc6e5652c93d44e5f2da45e30b12eabd110aeefc609b311b55e2678a66c` |
| `deploy/environments/staging/database.env.example` | 254 | `sha256:6b4c64bc1d209175fb50724152a54aae0df637fb5b0ad1eb43f737e2a1a91397` |
| `deploy/environments/staging/storage.env.example` | 188 | `sha256:04de4558880ba2234b3f050627b84cc6ac991e4066dd63b64caf441bb1e5051c` |
| `deploy/environments/staging/task-queue.env.example` | 175 | `sha256:933642584aca496a0581c1ea5ad68dc97c9de1f773b3aede6854ecf3d01840ce` |
| `docs/BUILD_MANIFEST.md` | 4236 | `sha256:9a414fe37ef954d23a740d76a0f94847d74d8349b865e29bcce3fba6ee0ad9a0` |
| `docs/CODEX_EXECUTION_PROTOCOL.md` | 6435 | `sha256:8d474673d198f1184dcd43685eebbeb6525da8d08539f753b4fbc36506935c88` |
| `docs/CODEX_START_PROMPT.md` | 3364 | `sha256:d16774413884baab4c632f3403290e2c94a18100bcb9a8e61e539f1873ef749f` |
| `docs/START_HERE.md` | 4326 | `sha256:4c58840d7d30b71869b76b028f89928e6a676315a242ccd72d5c7e4693149feb` |
| `docs/adr/ADR-001-langchain-langgraph-architecture.md` | 7117 | `sha256:6bcf17ea46d7d2cd484daaa18dca95b40f4801fca984b32171e49fb0fc8212bb` |
| `docs/adr/ADR-002-live-feedback-observation-port.md` | 1619 | `sha256:e69703200f1c96d80389f30ce1860904c3e60dd44a11457a55cbba130facb035` |
| `docs/adr/ADR-003-browser-first-incremental-development.md` | 1722 | `sha256:6cf38f0df1f6e6edc4c073d522d1009c688b787ee2dd363b15ba8cb94d9d3e56` |
| `docs/adr/ADR-004-workspace-contracts-and-local-state.md` | 2493 | `sha256:5c544d9a0f4ec7ac064997b7c019a0a13358af8c034272b34d82aba23f69e2a3` |
| `docs/asset-provenance/jev-business-pilot-documentary-v1.json` | 951 | `sha256:16c4036102a862b4b14bb6a1033b225d30edca6317f8efa6a3d57c77f6812599` |
| `docs/asset-provenance/jev-routing-comic-portrait-v1.json` | 937 | `sha256:ab49fd9657b38395e18afd4d93c75f7492c84b992a483b59a4c95842487fc711` |
| `docs/asset-provenance/jev-type-vs-decision-paper-v1.json` | 945 | `sha256:920e00da6a399bd3a2a0870a4484980d8eb4a9ffc33d1692cb31a370e31a34b3` |
| `docs/asset-provenance/rag-evaluation-field-note-landscape.json` | 1097 | `sha256:ed04e79e6ee748a49251456adc7896eab23dc2fb784b9c2ed6dc47987deda7ba` |
| `docs/asset-provenance/rag-knowledge-evaluation-cover.json` | 2055 | `sha256:9ead805e3f85510fd99bb1141820e3c340d855d0ab761ac0f169231056091f3d` |
| `docs/asset-provenance/rag-retrieval-traceability-portrait.json` | 2053 | `sha256:5b1ee8a4759970c1247f19636d45bfac9ae641c79bb9f191ae5cf76163a497c5` |
| `docs/asset-provenance/rag-topk-retrieval-observability-landscape.json` | 1250 | `sha256:5dc77df75b3b6935a6959278b2378d8ed7e69ac0811d42baa6256fecd5a80c99` |
| `docs/audits/contract-gap-audit.md` | 5408 | `sha256:459bdaccc9b30e1bc261071c2339dea55cc1e184496fc31b9fac35d535e923ed` |
| `docs/audits/foundation-overall-audit-2026-09-16.md` | 4673 | `sha256:56c57a8e8b88a822bd92caa160ae25a9218cb830eea78fe43012f5531f50648c` |
| `docs/audits/v2.4-readiness-audit.md` | 8467 | `sha256:b6b55062aeb76aec161e953aee93a3895f3de7a093667de704ffdad05459eb3c` |
| `docs/audits/workspace-overall-2026-11-03.md` | 9299 | `sha256:8fff41285951b373fab35cb724a862a48f6734188ecd87a68f68edb077a85fd6` |
| `docs/bidirectional-topic-pool.md` | 3724 | `sha256:cc0c5b8090e5880cb89cd5faff8fd886b9fa3108dc9e65ce0d79218c8ca4cb9c` |
| `docs/browser-development-plan.md` | 40966 | `sha256:e54258e2280420522bd84afdbec5a153a5999e2bb229512313d8f127ba6d1554` |
| `docs/content-generation-recovery.md` | 3982 | `sha256:7b58d825394164045bd0e050244c024689288f741617833049902d3e34d8edd6` |
| `docs/content-workspace-upgrade.md` | 3699 | `sha256:76e4a43b0210dfccda976994f6ff31bc2a917436d6b282ab73077c78bdfd9702` |
| `docs/contracts/analytics-event-catalog-v1.yaml` | 3824 | `sha256:b2d88dd46cca297df1c20e379da4a6796ba338463fbd3d607e4ba9140d480775` |
| `docs/contracts/contract-manifest.yaml` | 95060 | `sha256:06c25bd4de27b1e99d6f551d9a7e31cca576b00abe4de3f7512f80fa279f50bd` |
| `docs/contracts/event-registry.yaml` | 74324 | `sha256:6b41c5bc25869e6e24504c78a4cb684d65eac649993714b55a11e6e02456bb20` |
| `docs/contracts/migration-manifest.yaml` | 75595 | `sha256:27024feee1e689b54a000b21a0679d06cb2e76b66805fc267260e09a3d8703c3` |
| `docs/contracts/state-registry.yaml` | 36536 | `sha256:23ed22eeec5acaf98306fdaba94a868f1fbe4296799034152fc80785b7a2cbb2` |
| `docs/design-system.md` | 4132 | `sha256:c7d26818d29b31dfdd031c86c6b154253686d98b9df4b4a00e5a96ecd9c5ca27` |
| `docs/douyin-comment-automation.md` | 6373 | `sha256:7b0d85091d74bcb807a0101e081760028389e377f35865779c6cc46a16423803` |
| `docs/evidence/browser-a01.md` | 3647 | `sha256:bfd1065f238a457e7694823a363ec643b844ff60e9b209a11ad2be3f8a06300b` |
| `docs/evidence/browser-a04.md` | 4664 | `sha256:ef29c8a6418aa8436127c701de002611416120a316a2f9373fb0d4d89c6a0541` |
| `docs/evidence/browser-a05.md` | 5251 | `sha256:f4a05cf56025354ae114f2cd4cccb92fa0d414afea313e5eacd26905b08151ce` |
| `docs/evidence/browser-a06.md` | 5311 | `sha256:183fafc94737212efa426da84946bd6c6efd6776cb84cb2165a52657d693fb12` |
| `docs/evidence/browser-a07.md` | 7201 | `sha256:12e7a18b5441b31bd1baec6b2cca44c24da08c5e7d7e0c4c28ccd95b6f9043db` |
| `docs/evidence/browser-a08.md` | 4823 | `sha256:50442df718813d44fa7861e3aec7a1dbdd4d1829e77a699866aa8a49a81a6325` |
| `docs/evidence/browser-a09.md` | 5925 | `sha256:6217e374498a584e472e5957f43f4b994840084d087b9632f2e879f952dcb25a` |
| `docs/evidence/browser-a10.md` | 6139 | `sha256:afd867387fe8e2b12f7ef03148d0bc20839686eec789092c620c5b60edc114d3` |
| `docs/evidence/browser-a11.md` | 5736 | `sha256:405fdebc0a9f71f9d84b2ef787f86f8d97c3a9e792a8722bfd530deb105244da` |
| `docs/evidence/browser-a12.md` | 5395 | `sha256:0068928711930b11e3531de87c00dca71da30e40f98fb0f63fb14cb00541c71c` |
| `docs/evidence/browser-c01.md` | 7505 | `sha256:407e5dca5334e327c6b4c599a2c37ba86fe46a2311a90392843a8f2cf6ecce44` |
| `docs/evidence/browser-c02.md` | 3142 | `sha256:cdc3d307992682d0850ad0a8026fc1401427faecb2dea6ae1b04d9e1d094c69b` |
| `docs/evidence/browser-c03.md` | 2799 | `sha256:e7b23060b38cdc8d47e874903226242060578af170b9366952817c5320879744` |
| `docs/evidence/browser-c04.md` | 2352 | `sha256:a080a60a795fd509eb40a93969533d41dfdd35224cb7b8787aeae64ab1b6c832` |
| `docs/evidence/browser-c05.md` | 2489 | `sha256:8c83cf087d6e4650042ed9c4b1d591ae47f59cf8077e0e483f277180b1e2ca04` |
| `docs/evidence/browser-c06.md` | 3733 | `sha256:44e93d95a1275e8378c505d730011b18a0cbeb548541e0f923bccdead314c101` |
| `docs/evidence/browser-c07.md` | 3475 | `sha256:3ba0040290ad4c391c62370ba67bf4806c577d8296505049f212998f7861c3b6` |
| `docs/evidence/browser-c08.md` | 3242 | `sha256:1a92ab39efcf82ce3ff5715d41d08b3230f5c1aa20738a7c7c7d4bada5ea39e6` |
| `docs/evidence/browser-c09.md` | 3530 | `sha256:e596a96cda1cac64401ac2f9e377d9dd400623d6f425f65f4dac8dc169bb415b` |
| `docs/evidence/browser-c10.md` | 3776 | `sha256:679bd3a520e6b05df8bba46bfc558e7c35315396b377bec6911926e8ea2b6233` |
| `docs/evidence/browser-c11.md` | 3893 | `sha256:38193b86db76ee5eb8e22e93b63a3e397368cf40222c346cc88674f8a088c28b` |
| `docs/evidence/browser-c12.md` | 4043 | `sha256:a56249bca525e0b5c395c3e053df4135a20a99c422e8f0067246e8edabf664cd` |
| `docs/evidence/browser-g01-audit.md` | 6387 | `sha256:2626bd57b29c78ac57809e91b8576a7bfbf4632b448b78ce3646cb2a51f19878` |
| `docs/evidence/browser-g02-audit.md` | 6448 | `sha256:226300a6da624214c43725cbc52a341aa3d87f407939a626c30ad5481bef3a51` |
| `docs/evidence/browser-g03-audit.md` | 2998 | `sha256:f42e75f38ebbe89f251da990dca52183bbb48d430ff8b0190be7aa70467f76e4` |
| `docs/evidence/browser-g03-catalog.md` | 9792 | `sha256:54c9fdd531c30fa94474172a1a8162c06a7e649f68117708ff14cf2f8a38c6db` |
| `docs/evidence/browser-g03-foundation.md` | 2901 | `sha256:0f2bea17e88f20ced38ec26b04a8dc78485bf8f91072198a789c7dcc8af66cb6` |
| `docs/evidence/browser-g03-paired-backup.md` | 7017 | `sha256:15500d837a66ada43f65b8d96e04e9ba173205efd55b818ea42ca6641c9fc96a` |
| `docs/evidence/browser-g03-reference-preview.md` | 2562 | `sha256:78965240bfee05825ce56bd0dc667fabf8ac6bd7d9634b4b482390ee58380901` |
| `docs/evidence/browser-g03-writer-coordination.md` | 5117 | `sha256:a79c0544746854fb180c5c9410e1961bb8a1e9accd47ef6ab082c32e9d447072` |
| `docs/evidence/browser-g04-import.md` | 7825 | `sha256:0f94ed953369286c885a4a3f5f5b1008bc267c7d810ce8996f8e27fd8445e3b0` |
| `docs/evidence/browser-g05-costs.md` | 1811 | `sha256:a46881862f6824a7a8203b418515ff272e406a6a964dc92f80e5cfd0b3e04b63` |
| `docs/evidence/browser-g06-columns.md` | 1797 | `sha256:6f0f7d22096c12169a2549c09baa21fc9a36b5561d1a299d501ff4c5f791c873` |
| `docs/evidence/browser-g07-experiments.md` | 2039 | `sha256:8367f2361eb252545965bd0a468ee9f48e197bcf0a5c188c1f8a8f2d0c8a9b34` |
| `docs/evidence/browser-g08-owned-site.md` | 2044 | `sha256:0d344865e632972aafb792c5ffd5891a2a53315df9efcb0f7e9cd92114dda821` |
| `docs/evidence/browser-g09-collaboration.md` | 1588 | `sha256:26c7fdfa436a8414e6371957d0db0c4f5f3f96038ca07fc45b8bb25ad775c4af` |
| `docs/evidence/browser-g10-expansion.md` | 1410 | `sha256:27fc6478a2097649e846193e1ddcf8754ceb9ddbdab3bb5ba4e274cd9bb8cf1a` |
| `docs/evidence/browser-s01.md` | 3660 | `sha256:583782fcd4d1670c8e635bea82971accd495a5d35565ba461ae25e1945eb9fdd` |
| `docs/evidence/browser-s02-audit.md` | 11344 | `sha256:aa3ee35264f48aaab3e95ef3c3a638bfe16b809d583313973dcfa192c5333e03` |
| `docs/evidence/browser-s03-audit.md` | 7094 | `sha256:bec378090c27d139c554fcad69b4c768d95f6ee5c207ba7f9c10c14141a06be8` |
| `docs/evidence/browser-s04-audit.md` | 8410 | `sha256:15cf6fc2862fe3d5f9a80f56b3d7e202666165899622e2c086942677bd3f4101` |
| `docs/evidence/browser-s05-audit.md` | 8193 | `sha256:96fbd5123072b439b54d03010bd0887d4066ec3321d8d3c335c4c399ca30bf8b` |
| `docs/evidence/browser-u01.md` | 4245 | `sha256:a67a3aa399db40e7228ca9d4e230bac8b94868d1c5d1f86edb974cef41feb1eb` |
| `docs/evidence/browser-u02.md` | 4279 | `sha256:d7e35b9852eef78c66ce11b49600d963a81ac8231fb4d53801bbd539a9717735` |
| `docs/evidence/browser-u03-audit.md` | 2757 | `sha256:63f1d0975456d4ab5b2a5021c7c339cd4f108e39980968c75f5a804a11aeadc1` |
| `docs/evidence/browser-u03-u06-acceptance.md` | 5366 | `sha256:5ea42925dd3697a7cffe0a43fc8e2a3a1b3a5bccf20a9fe78ca65aff0d6e5d10` |
| `docs/evidence/browser-u04-audit.md` | 2831 | `sha256:05f29c2b42fb1efce8d2a6f7b81b2deea6aa0dbf631af36df1cd81788fc0e097` |
| `docs/evidence/browser-u05-audit.md` | 2977 | `sha256:3014a0e26b6709928e04cf938ac4267af2aa8375dc67015c050055229e62db62` |
| `docs/evidence/browser-u06-audit.md` | 3479 | `sha256:42735477a984b595599bc6aef1fd77af5dc4e354b093692d9f9a9be0ab468e85` |
| `docs/evidence/browser-u07-audit.md` | 1986 | `sha256:5b6b9f71e2d6ccd8fce1fe92a72bf5a32b56ce81bde70c2b55b5e352ae88bfd0` |
| `docs/evidence/browser-u08-audit.md` | 1302 | `sha256:58c1cac3c6e410606ae4fb4eb64b54e091a3ee44f3973d5276ca7d967af2177f` |
| `docs/evidence/browser-u09-audit.md` | 5568 | `sha256:44b82d07d26a93bb0ac8878e9d9ccf7b91057f206bacbccdec6f52036b3cf96b` |
| `docs/evidence/browser-u10-audit.md` | 3740 | `sha256:1376c914de8eb653c25f3aa9c7c04d409dfb3c311c173d9da62b7e53d892db6f` |
| `docs/evidence/browser-u11-audit.md` | 4951 | `sha256:0163a71997c686c416941fd159158339d54a03420dc3f2045d53fd4b761568e2` |
| `docs/evidence/browser-u12-audit.md` | 3192 | `sha256:5a43c317c64d9e37f82d1a12deca7c3ba570b77a58805c434df6288ad54917a1` |
| `docs/evidence/browser-v01.md` | 2317 | `sha256:44bf016e8c9247d80bf58862bdb9c47414a02890a41ca023824df3c7abd40199` |
| `docs/evidence/browser-v02.md` | 3091 | `sha256:91c35ff0653019fb53468a1cc4fa9a28aaf0e7e4262d7f7c80cc41db13fc081e` |
| `docs/evidence/browser-v03.md` | 4622 | `sha256:67a3c799c276e4084458d7e28299cb1a0200e2146983308df4228de1ab97be5e` |
| `docs/evidence/browser-v04.md` | 2882 | `sha256:71189d9413ab7b62994c6841bf971fb153a3227152f19a39cf8611a949df2d20` |
| `docs/evidence/browser-v05.md` | 2766 | `sha256:b4134b547559a6182ec81a37dc2a63255796dec9b81dc2651648609cfdc053e1` |
| `docs/evidence/browser-w01.md` | 1588 | `sha256:d6cc98daf10772960c22eda14e9a907d80ad6a58049ff63bd9e72b291629c7f3` |
| `docs/evidence/browser-w02.md` | 1886 | `sha256:78179060a4c3f0f66bfe6a0fb48b4e28694d28109eab448381587f06daccc78a` |
| `docs/evidence/browser-w03.md` | 1985 | `sha256:f269bdd8089a637ce505caee8bbf44a0edf2d81dae2bd79560c1338b647b07d5` |
| `docs/evidence/browser-w04.md` | 3090 | `sha256:2a175a03b1eeb00ab584d459eb5711c0edcbaa0f212869421f04cc3ec6614d3d` |
| `docs/evidence/browser-w05.md` | 3080 | `sha256:87ba5095f06e752b9a117a82c613a207b3bb720a13f46a1e1ef746d293faba57` |
| `docs/evidence/project-regression-2026-11-03.md` | 3489 | `sha256:283c11b1a54c6548c92a6b4c4fb0dec379ecaba0d2d702a4382f756b0d2223b5` |
| `docs/evidence/workspace-architecture-decoupling.md` | 4395 | `sha256:939e118559d69e9a01bc9d1c089c6c3fb5ff9656758def6ddc7cb3d7191f167a` |
| `docs/external-dependencies.yaml` | 1594 | `sha256:6b5093923f164dee704973cf991c855d284e76c708d4f744e66fa6e139052c00` |
| `docs/foundation/ACCOUNT-CORE-001-EVIDENCE.yaml` | 656 | `sha256:1e92b84f60f17260811f788203d46644272d27d8b7b3bc9233a5191291ffc8c3` |
| `docs/foundation/ACCOUNT-OAUTH-IMPLEMENTATION-READINESS.yaml` | 3284 | `sha256:7b1f6bb72028c83ff52ea86b61f791c95a40361d1d410452558812d0ec4665ce` |
| `docs/foundation/AGENT-CORE-001-EVIDENCE.yaml` | 597 | `sha256:e2c26237ac23c0a2e8ea0d2c8e5b54661acbed39e0ffa9a47e95cf143d460980` |
| `docs/foundation/AGENT-CORE-002-EVIDENCE.yaml` | 642 | `sha256:4cd39e0ba220302ed52388bab68841473ef0bad893a89f1ea850be9d668ea0b2` |
| `docs/foundation/AGENT-CORE-003-EVIDENCE.yaml` | 597 | `sha256:2057466d860364c8742857c008819b902d7591b15a24690eb444b779d8129034` |
| `docs/foundation/AGENT-CORE-004-EVIDENCE.yaml` | 573 | `sha256:c032595684608e04c23339d4b97af685b816e8eb01b825a73a399885e3ff7390` |
| `docs/foundation/AGENT-CORE-005A-EVIDENCE.yaml` | 1570 | `sha256:201689f64174eee1cc4b49e80731656f0b11552571ca88f12fb0ab9ecb460b16` |
| `docs/foundation/AGENT-CORE-005B-EVIDENCE.yaml` | 1647 | `sha256:29a82229156d7af0047d2cd39778669300a04bcdc52ce050713e08c381498752` |
| `docs/foundation/AGENT-CORE-005C-EVIDENCE.yaml` | 1814 | `sha256:718d617f2978824ee3e1ac8e6956924694d7885ec9c8f531140761e7e96ac34d` |
| `docs/foundation/AGENT-CORE-005D-EVIDENCE.yaml` | 1790 | `sha256:2afa9676be0e273221b913b672576ef9bb359c63cc80724603b3cdb99e57e060` |
| `docs/foundation/AGENT-CORE-005E-EVIDENCE.yaml` | 1714 | `sha256:a898b9af1b678d272c7cea9e55ad462689fa13c1c7b0bbe47f2d567547f2154d` |
| `docs/foundation/ANALYTICS-001-EVIDENCE.yaml` | 2518 | `sha256:c86bea4c9aaa7fc0a104b4db9d2f5984f7279449d71396f6067b895cf4de7654` |
| `docs/foundation/ANALYTICS-002-EVIDENCE.yaml` | 2417 | `sha256:deb1e1a62e68c2809ac2bf434034274b5d25fc8c09541dbd61708b1d024a24f7` |
| `docs/foundation/ANALYTICS-003-EVIDENCE.yaml` | 1953 | `sha256:7416ec55c5269a23ee87e97f67135a65386b37fd101c724c39803305d3a3e623` |
| `docs/foundation/ANALYTICS-004-EVIDENCE.yaml` | 1769 | `sha256:af3b84679653864c1f45ce1412f25411b30bc5ab8b6957a8d64105345cbf5ea6` |
| `docs/foundation/APPROVAL-001-EVIDENCE.yaml` | 1478 | `sha256:c1ebec0690fb91e8b780eb611fe438528f076d1f26061e0cfd29ef4cea7430e4` |
| `docs/foundation/APPROVAL-002-EVIDENCE.yaml` | 1415 | `sha256:7e5bf11d1de7a5433f90a2ca062449a27afa71d7d9d9159d07708ba4c953bad3` |
| `docs/foundation/CANON-001-EVIDENCE.yaml` | 1488 | `sha256:d96649684d19a32e594d6c321dc20f9d78646fd6bbbfe6a836432a153a2dee58` |
| `docs/foundation/CANON-002-EVIDENCE.yaml` | 1223 | `sha256:8aa938757c0da4af7584dcb47dbbbf302564ae5a5a253be21a368a6684468cdd` |
| `docs/foundation/CANON-003-EVIDENCE.yaml` | 1003 | `sha256:998f33f039177af7e5ef4fe886bb31a36287dd970329a3f93d96e12536dea449` |
| `docs/foundation/CANON-004-EVIDENCE.yaml` | 1665 | `sha256:8c7bf3e6f1f44dcc054e65c5cb89f90037ab3089695729e08ff48fb3f56a6b0f` |
| `docs/foundation/CANON-005-EVIDENCE.yaml` | 1623 | `sha256:09e48c51685cbe597ce473b8823d0237604cee0c1ad118df1606c4a56536553e` |
| `docs/foundation/CANON-006-EVIDENCE.yaml` | 1557 | `sha256:d60ac1305419d3ac6a97df3bdc1a1c33c73c41ecd8acf8993c47c622858fe6be` |
| `docs/foundation/DIST-001-EVIDENCE.yaml` | 1806 | `sha256:51b75ca52634fdbc96f6f2433505e31d786fec98d69c86bfa55496d6c50f8011` |
| `docs/foundation/DIST-002-EVIDENCE.yaml` | 1393 | `sha256:757bbcc7fb30b16d881081ea041db2fe06592a2165132deec0e27cc0ea91cbd2` |
| `docs/foundation/DIST-003A-EVIDENCE.yaml` | 1419 | `sha256:444fde7b2d738b0f2f308264804b1587a3d1903b1439380c6f9c50a59c672268` |
| `docs/foundation/DIST-003B-EVIDENCE.yaml` | 1465 | `sha256:85211deaace0c3d512f42bb95d7d0d014b6bbaeb822aeb89addb7e6a80262967` |
| `docs/foundation/DIST-004-EVIDENCE.yaml` | 1510 | `sha256:06791562bf51ad4c7b9065425e90047649d9026760933f7c1f7434e73ed2c802` |
| `docs/foundation/DIST-005A-EVIDENCE.yaml` | 1400 | `sha256:999b9525ddcc11bc2ea898bc20e4495fe7ba98cccb55863247f2b398b0d29d7f` |
| `docs/foundation/DIST-005B-EVIDENCE.yaml` | 1341 | `sha256:ec03565351de8564ea9b313d2378686434d4ee6966fd5b22008c6007a4e25592` |
| `docs/foundation/DIST-006A-EVIDENCE.yaml` | 1436 | `sha256:ba0a556614c534a3f004ec1ba328adb7aabfc4b1c8a45d38bf998fce378e87f9` |
| `docs/foundation/DIST-006B-EVIDENCE.yaml` | 1438 | `sha256:35f88a3c77781fb10ac1943e0f540221a735e93653b6b6e55a74115de769d008` |
| `docs/foundation/DIST-006C-EVIDENCE.yaml` | 1606 | `sha256:1d7bdf6f83dd208d686a4e8cedc2ee9f0a48caa5b0976bdef07ff03106c19316` |
| `docs/foundation/DIST-007-EVIDENCE.yaml` | 1570 | `sha256:8375663ee749ca4a65b2c5d15b9c73f5981f9bb1f16f05d794e33e8d263f3ad2` |
| `docs/foundation/DIST-008A-EVIDENCE.yaml` | 1394 | `sha256:8ec2d3a084d365481c369b3579ee2d95ef20ecda856e663b3c4bf353e675f861` |
| `docs/foundation/DIST-008B-EVIDENCE.yaml` | 1585 | `sha256:067ce05048fbc189ba7ca0258a9b94e31a1d5569119a2fbcf4e4600fb227308b` |
| `docs/foundation/DIST-009-EVIDENCE.yaml` | 1460 | `sha256:7a9578078ebe64593d75ac8ecb7dd8ec2e5a6fb78445393ff72a22f087e95570` |
| `docs/foundation/DIST-010-EVIDENCE.yaml` | 1726 | `sha256:6a3da7a08b3d49bcc75ab4c562dd16cc6b78fe05d5b0e72a5462a25c43663e70` |
| `docs/foundation/DIST-011-EVIDENCE.yaml` | 1754 | `sha256:7328d2c54da5116cb19094aed23652af64c5b718f6e0f665cd6ef16b792c86e5` |
| `docs/foundation/EVAL-001-EVIDENCE.yaml` | 1838 | `sha256:76a850368f9a66956c297f61b9da5198c1f1f170f31c34d9cd4d4f85d545ee1f` |
| `docs/foundation/FEEDBACK-CORE-001-EVIDENCE.yaml` | 636 | `sha256:5feb4039338a85917685299c8c225be15c7dc2f42360aef12b807c90ae32d1fe` |
| `docs/foundation/FEEDBACK-CORE-002-EVIDENCE.yaml` | 1874 | `sha256:d1648d7998ea54ed2e7b0ec6172390c21499b4121493c4ee8c770cf4c41d430c` |
| `docs/foundation/FEEDBACK-CORE-003-EVIDENCE.yaml` | 1108 | `sha256:aa8d131513ed9e249f54a89810931e44c28c24ada394d4fd25fb533dadce4dbe` |
| `docs/foundation/FEEDBACK-CORE-004-EVIDENCE.yaml` | 949 | `sha256:5587be75b3feefac154e511e7d1c501f8e04101e2787ab7f2ac6c56be9d16ee9` |
| `docs/foundation/FEEDBACK-CORE-005-EVIDENCE.yaml` | 1015 | `sha256:1e1135fb229a67086b674b6945145bedf225cd67018cca5ab9c14e09ac0fd391` |
| `docs/foundation/FEEDBACK-EXP-001-EVIDENCE.yaml` | 935 | `sha256:b1cb45f7245debd2a3da41a4ef7c66815f65fa49504ed0bcca05dd58c4a38da4` |
| `docs/foundation/FOUND-000-EVIDENCE.yaml` | 1849 | `sha256:80729f59f9ef60904bedd8041be9e8f158f9b6751285435f2c33172fcd54bc83` |
| `docs/foundation/FOUND-001-EVIDENCE.yaml` | 1678 | `sha256:70435cd3ce3cba5294de5aac10acc6907f32872bed3480d9292e765cbf23f6fa` |
| `docs/foundation/FOUND-002-EVIDENCE.yaml` | 2003 | `sha256:22ef5c1fd98294e82b90652769db08bbe65defaadd14fda1dee282acb5089c0b` |
| `docs/foundation/FOUND-003A-EVIDENCE.yaml` | 2407 | `sha256:a7927a37f7367428a39fb29532efdafdfaf70b0f727105df8511e79f30582d86` |
| `docs/foundation/FOUND-003B-EVIDENCE.yaml` | 3463 | `sha256:5b7ed15e053d44e7c45a53262b7b6e63cc75860ecb832e0ecfc5ce482d570a54` |
| `docs/foundation/FOUND-003C-EVIDENCE.yaml` | 721 | `sha256:e5f05595b1643b8d038660200ff6dcd34f94e694f5680497f0ad914f823c88d6` |
| `docs/foundation/FOUND-003D-EVIDENCE.yaml` | 2411 | `sha256:4cf767d165243245e862331cd3ee352a17bc95483151b356b13955967950f47c` |
| `docs/foundation/FOUND-004A-EVIDENCE.yaml` | 2444 | `sha256:58542ce8707698f986b9677783067da3432eb77658167df7b3eea357b2ab6855` |
| `docs/foundation/FOUND-004B-EVIDENCE.yaml` | 2826 | `sha256:c53fd5fbb07e142ae5d8fe6bd2a4a57689b26720907eef9e768a551e9846a0e1` |
| `docs/foundation/FOUND-004C-EVIDENCE.yaml` | 3270 | `sha256:caaed825de5d22719c14a18f8244dc60cd6fa9df61d06641eaa9947ba5bdbc72` |
| `docs/foundation/FOUND-004D-EVIDENCE.yaml` | 3893 | `sha256:2079dbd44be3b580d0c7533534bf1a477be5df57a6e1a585308b09907218bdc3` |
| `docs/foundation/FOUND-004E-EVIDENCE.yaml` | 3094 | `sha256:52af8dccf3b78d34c561701cb6c3c22c6fdf59240f99925808f525348fd041fd` |
| `docs/foundation/FOUND-005-EVIDENCE.yaml` | 3511 | `sha256:53e92ccdd067e1be6f28c4e1713f657798234342041777331f57df804eb64626` |
| `docs/foundation/FOUND-006A-EVIDENCE.yaml` | 3355 | `sha256:61836e704a01393562c4314653113836cf24d5e381269193780efe2b58ae4489` |
| `docs/foundation/FOUND-006B-EVIDENCE.yaml` | 3455 | `sha256:cfd93dfdec9d23bbd2dfa104bd7b3df9cb7c11af2774d3bf3901f41ad0ee0231` |
| `docs/foundation/FOUND-007A-EVIDENCE.yaml` | 3197 | `sha256:07b5dbf52537bf1daef94d06cf13203262ee67cbd1dfeba067e027d38902f31f` |
| `docs/foundation/FOUND-007B-EVIDENCE.yaml` | 6008 | `sha256:0a75818b40217e191da09a99be066f9c96d24449498532f6c641dcb6bd8841b2` |
| `docs/foundation/FOUND-007C-EVIDENCE.yaml` | 1245 | `sha256:7b3b1131dcc5055c8158cdf3690943c845962e1e551a47debe52b5ed710711f6` |
| `docs/foundation/FOUND-007D-EVIDENCE.yaml` | 1094 | `sha256:06eac41bf3f63004126ac665fe4f9fa309a345fbd7fc4514e572972c9032728e` |
| `docs/foundation/FOUND-007D-PROGRESS.yaml` | 1009 | `sha256:6fd680a1cbffbc87e78e41c2c0d7134f59958089bb051a1996b364c6642d31eb` |
| `docs/foundation/FOUND-008-EVIDENCE.yaml` | 2640 | `sha256:837e32080915eb910d2792d8b2b307e010bed3071929bf8b75796643a9452f81` |
| `docs/foundation/FOUND-009-EVIDENCE.yaml` | 2278 | `sha256:997ccd9bbb4ebe581bfaf35937281a72d22bc4acc2d83379dd12b7c3253452c7` |
| `docs/foundation/FOUND-010-EVIDENCE.yaml` | 1322 | `sha256:23ac2d66d02bd8570ff81b1576e5ce5202fa67de9c84fc90c7213768f3f4f209` |
| `docs/foundation/FOUND-011-EVIDENCE.yaml` | 1152 | `sha256:99603b0968fc64fde79ded98f5fa89bb8441af5809eeff4b55017360ef900063` |
| `docs/foundation/FOUND-012A-EVIDENCE.yaml` | 1117 | `sha256:36a95be72f11e0993b523e5a8aded90a5f227e0aeaef4dd9a69b3cb12894eca7` |
| `docs/foundation/FOUND-012B-EVIDENCE.yaml` | 947 | `sha256:232ad1498fdbcdf83ca38e76e7bbff0ed3c50e69229734e1dc476c3b43ddd3c6` |
| `docs/foundation/FOUND-013-EVIDENCE.yaml` | 830 | `sha256:a2e65fe16d00ac240ced29597f7845aaedb7f1e375d4377058ea181ce3b28103` |
| `docs/foundation/FOUNDATION-RECHECK-2026-09-16.yaml` | 660 | `sha256:a542eeb27ce8163c8bd051d65cf05efbf8149836517bfdf9c486df0260e52c18` |
| `docs/foundation/GEO_CONTENT-001-EVIDENCE.yaml` | 2632 | `sha256:5cd4948a294f18e48399c09500c295fe614e91440713966a82728721bcd97249` |
| `docs/foundation/GEO_CONTENT-002-EVIDENCE.yaml` | 2630 | `sha256:5727b68d55cc97d06513707bbb97dec1d1c36b26bb17d554d57d23a152617b00` |
| `docs/foundation/GEO_CONTENT-003-EVIDENCE.yaml` | 3131 | `sha256:d576bc12daf891d1abfaf77c19d9e50600b48455b2913338aaf5e4dd5a7395fb` |
| `docs/foundation/GEO_REGION-001-EVIDENCE.yaml` | 3484 | `sha256:cee94785228c144a40962f3b7895b85e195201f5232fce6bfb99ff669f7a479f` |
| `docs/foundation/GEO_REGION-002-EVIDENCE.yaml` | 3566 | `sha256:b6eed210aec759cfb2eb2dfc31694afca1ef5a3120dfd54b33f3cdbdc8959c6b` |
| `docs/foundation/GEO_REGION-CORE-001-EVIDENCE.yaml` | 642 | `sha256:ff119ac5d6b22a001c00467d7075a4af3dde142ea94e639d9b9504dd61047d59` |
| `docs/foundation/IAM-CORE-001-EVIDENCE.yaml` | 666 | `sha256:6b39437597443803555694bad122cafa0648ba9bdabe11a95e7d1215bbf97bfc` |
| `docs/foundation/KNOW-001-EVIDENCE.yaml` | 1736 | `sha256:e98b0da2f54f0a99cda808cf66da12f8f558a703494b0dc037927bd79e17203c` |
| `docs/foundation/KNOW-002-EVIDENCE.yaml` | 1584 | `sha256:f2b874f467090073d6e9b71201264ddccfd727fb03c62231fde1aa5099d509c4` |
| `docs/foundation/MEDIA-001-EVIDENCE.yaml` | 2540 | `sha256:69b9126d0453b66f56f72e7095e1fc172d9cc6846060bb14224fe4af42579238` |
| `docs/foundation/MEDIA-002-EVIDENCE.yaml` | 2621 | `sha256:7e019a2aa0dfd8ccb80fdf9fdb439a224ea11a7e03797ef939c04e8d63b5a3c6` |
| `docs/foundation/MEDIA-003A-EVIDENCE.yaml` | 2432 | `sha256:13b43c7871845a6153327172b3814ec35cd66431af2ae7899734470167304195` |
| `docs/foundation/MEDIA-003B-EVIDENCE.yaml` | 2737 | `sha256:3c767beeb5ad2343f50780c7e9acbe010b2fb22fdcbe14bfe8dd56bb4ef7ecac` |
| `docs/foundation/MEDIA-003C-EVIDENCE.yaml` | 1478 | `sha256:05e36298803735bdedf3b182c31ee066571b308867f92198c125a8a89ab7f85e` |
| `docs/foundation/MEDIA-004A-EVIDENCE.yaml` | 2447 | `sha256:0ff035bdd6352455141e7dd2f4803e3361221bfb668f4d36a19010aa7d8a2e32` |
| `docs/foundation/MEDIA-004B-EVIDENCE.yaml` | 2447 | `sha256:55c393538e730ed0ed955fbd6e2897b0f22e61a2c4059573e7d6b94fafaf4837` |
| `docs/foundation/MEDIA-005A-EVIDENCE.yaml` | 2054 | `sha256:6c17758575d86b77c8e019ef5a696cc4785443f747924778977c97698af29345` |
| `docs/foundation/MEDIA-005B-EVIDENCE.yaml` | 1937 | `sha256:68c11ae3d3e616a6358e119f79970526ae9d3b7cb1a58789e8f36a7877fcdefd` |
| `docs/foundation/MEDIA-006-EVIDENCE.yaml` | 2014 | `sha256:97b54ee8b379518e9c24387bc5efff76a793bfb58d46a0b3f607db271d1c5113` |
| `docs/foundation/MODEL-001-EVIDENCE.yaml` | 1864 | `sha256:9b7660f3ef20a4cce86a73157b262b3c632899eea7b7454ce4dfb6bced901ca8` |
| `docs/foundation/MODEL-003-EVIDENCE.yaml` | 1789 | `sha256:723b3702317f800650a024b77715b731e4ca9ee84114b4379b52672e78b88a5a` |
| `docs/foundation/MODEL-CORE-001-EVIDENCE.yaml` | 703 | `sha256:4bca941549554862b595ea063ee8731aef25ae1ea4a6337399df732e9327a0b9` |
| `docs/foundation/MODEL-CORE-002-EVIDENCE.yaml` | 709 | `sha256:35d0e11a44b8a3fff8ed22ae9ad966960932870792a2f4e9b955f3b6bd39e495` |
| `docs/foundation/OBS-CORE-001-EVIDENCE.yaml` | 955 | `sha256:ec9ae04a2e155c3e415f4994206ac8f2fd990bbfa78ac4446841940460262374` |
| `docs/foundation/OBS-CORE-002-EVIDENCE.yaml` | 804 | `sha256:d36be30b9b925a9a8217359df3e8886a38276df8212bc547faa64ade1e1de1de` |
| `docs/foundation/OBS-CORE-003-EVIDENCE.yaml` | 833 | `sha256:13a7f0b28e2177f875c924c5b75d562a07e40f4b95c4117a37b88eabab675b9c` |
| `docs/foundation/POLICY-001-EVIDENCE.yaml` | 1537 | `sha256:ec3ccce33a507c8113e52e863e01d34312f06ab0e74ed564aa2d55795d169d5d` |
| `docs/foundation/POLICY-002-EVIDENCE.yaml` | 1525 | `sha256:41c5d0fcb5fdbf7a555132989fc6a096ed21eaf963791f1e753970d1f12e6f95` |
| `docs/foundation/PROD-001-EVIDENCE.yaml` | 1250 | `sha256:4007039c7f5d2936b3e4bfd99a3ee9c1d35a66d93306bf2d877c3a389b670b20` |
| `docs/foundation/PROD-002-EVIDENCE.yaml` | 1462 | `sha256:59c201684b1a1a34f7c7c5da0744b557e1476f90c4697a9ecdcaaaeaadb36eaa` |
| `docs/foundation/PROD-003-EVIDENCE.yaml` | 1391 | `sha256:a6d14a625c3f480a4fffb47d3cc5b25886a4b10853d94bfa1e57c3f454e9e0f8` |
| `docs/foundation/PROD-004-EVIDENCE.yaml` | 1689 | `sha256:3d1e47231518079074c6c89b66a0c6ff1d117ec0b190ebe1bd7766ddab3b3ebc` |
| `docs/foundation/PROV-001-EVIDENCE.yaml` | 1361 | `sha256:b313a2106fa331d1873bdebea7edbb066addb6f47c48566cdf09332c6a2c9c46` |
| `docs/foundation/PROV-002-EVIDENCE.yaml` | 1368 | `sha256:46564b4680412158b98e07dbe7978bd2d29b4e2d5462679a524c01da0315613b` |
| `docs/foundation/PROV-003-EVIDENCE.yaml` | 1357 | `sha256:2da35925d8cefc93f5998e1db1321f92cdb12a289302239e11c1412253a6a9fe` |
| `docs/foundation/QA-001-EVIDENCE.yaml` | 1541 | `sha256:78714f10d0cf763f7e7eb2c7242b5d4b83116362f9e70a48a7080e783d8e2153` |
| `docs/foundation/QA-002-EVIDENCE.yaml` | 1545 | `sha256:8a1cbb19afc26f4b324c3285ae8b623f1922e3668d2d77ea3e85e756f352d083` |
| `docs/foundation/QA-003-EVIDENCE.yaml` | 1420 | `sha256:e82a06b6e2cb3ec4ebd750340cabe4dbe49c9d2df718bbd4965ef072b3ee054f` |
| `docs/foundation/SCHED-001-EVIDENCE.yaml` | 635 | `sha256:6222f7691622628a14819f4100b62b3bb4a690d085ae94ad72b43f32c83b1cad` |
| `docs/foundation/SITE-001-EVIDENCE.yaml` | 1719 | `sha256:e86101b67a5fffbc8e959cd34cc34aa63667da3446a5d347060368c93f6b8e22` |
| `docs/foundation/SITE-002-EVIDENCE.yaml` | 2106 | `sha256:2ddc8340fdb63a3373864d65c86244c90ebb16ad9c76361903019512daeb13f8` |
| `docs/foundation/SITE-003-EVIDENCE.yaml` | 2150 | `sha256:6470ba013d17d57e67fa4cec33ce56735c1e6806dff9cd7fcdd2afa2d91a9c48` |
| `docs/foundation/SITE-004-EVIDENCE.yaml` | 2913 | `sha256:e07decaffc15223e5ac6f8f743b25a15b5fd71089e816821aea09d8f2d8dcbbf` |
| `docs/foundation/SUP-001-EVIDENCE.yaml` | 873 | `sha256:782a5a15405414e30d38b81f74f44df9f799172c0dd45a5eb06ea924efe2801a` |
| `docs/foundation/SUP-002-EVIDENCE.yaml` | 865 | `sha256:99550fe8bf5fbdd0e2ba589e7e3bcd9d12030f54fb094b32d4448df321415b04` |
| `docs/foundation/TOPIC-001-EVIDENCE.yaml` | 765 | `sha256:886ccb7a7304519d23dc4cd4935302ebb25144f877ca7965fa57da6635498623` |
| `docs/foundation/TOPIC-002-EVIDENCE.yaml` | 1179 | `sha256:86a9087b3c7112338a99427bbacec139bd509d518f43cb77ee78fbc722038555` |
| `docs/foundation/TOPIC-003-EVIDENCE.yaml` | 1141 | `sha256:bae9cf8cbd7aef4a4b7d3bec73d7bb185be37bd2fc4edbd2d358fa764e340bfb` |
| `docs/foundation/TOPIC-004-EVIDENCE.yaml` | 995 | `sha256:8ec97f61c7bd7c27e94052823633a0bd6ea5369598a313fc7cdbb75ce3f5f308` |
| `docs/foundation/TOPIC-005-EVIDENCE.yaml` | 914 | `sha256:a36bc07c979b71838b50e43c346519fae7662eed2225323a1dc85ca4f2999bd5` |
| `docs/foundation/TOPIC-006-EVIDENCE.yaml` | 961 | `sha256:67bbf2e9d7e23f35f4f2b8264fd9f498f7b5508cc4efe8f541b6753b588a7ada` |
| `docs/foundation/TOPIC-007-EVIDENCE.yaml` | 977 | `sha256:dc6ab1f21aa160b7d7a5b821b867c8bc6ba499bd3a2fd041642966fca73c1b61` |
| `docs/foundation/TOPIC-008-EVIDENCE.yaml` | 1091 | `sha256:e05c94245589c720572d86cf0a5002eb1d76289206334e491be9cb2e5ed10734` |
| `docs/foundation/V3-ORCHESTRATION-EVIDENCE.yaml` | 5669 | `sha256:ed34cfe52b79f27e6ede309988679ad52b6a1e0641c03c6dd076a3648c2ba81b` |
| `docs/foundation/V3-ORCHESTRATION-READINESS.yaml` | 2859 | `sha256:ebb48c75a03066c711c070461efec497b6393ecbe8b2a2f8f9d6f337b7223cf0` |
| `docs/foundation/WORKER-COMPOSITION-AUDIT-2026-09-18.yaml` | 1886 | `sha256:7918a2e5735bd53d2210cdedb4d2b4d05c648e947f3dc9d04c658df7cc23fe40` |
| `docs/foundation/WORKFLOW-CORE-001-EVIDENCE.yaml` | 654 | `sha256:d7972abcaaed67d1ccb8e5f2dd1b192db0eb797d4e09860138c4630c52665dc9` |
| `docs/foundation/WORKFLOW-CORE-002-EVIDENCE.yaml` | 917 | `sha256:8bdc21cfac1e51074b24a1b904e4264ddc1a900edc5d048ef56499bc625628a0` |
| `docs/foundation/WORKFLOW-CORE-003-EVIDENCE.yaml` | 759 | `sha256:7cb8b851e1e8dc15b349d1afe026a3095db852ba701b12a83a8d71d4a74fc95c` |
| `docs/foundation/architecture-guard-v1.yaml` | 4864 | `sha256:0ee120fc238a297d976466f0577f3463ea60dc21c74fb143abc8daebe0e03d29` |
| `docs/foundation/architecture-guard-v2.yaml` | 6563 | `sha256:758c88f9fd68bc7f3f5000f98989c088c9a509dcae936a3fb42d16c8074f394c` |
| `docs/foundation/architecture-guard-v3.yaml` | 7076 | `sha256:acab3b958613ef257752313489377344982106d504604490e89a9b77ca067935` |
| `docs/foundation/development-progress-2026-09-17.md` | 2794 | `sha256:11b8dbc2e735a2b53ca73de857ac8c14be55aac498e7f8230eb1b151ad9a9ffd` |
| `docs/foundation/development-progress-2026-09-18.md` | 9469 | `sha256:0d818f9213503ffb995c61d41e8da6aec986ca00ddd06fe94475322e06b9b6bc` |
| `docs/foundation/development-progress-2026-09-19.md` | 19750 | `sha256:de6c02321c95b00bd39aee2b0b60574141837f7ba1c9f2920c2a5bb739a9fbea` |
| `docs/foundation/development-progress-2026-09-20.md` | 17678 | `sha256:d31f5212c7df6d3033ce2dd6db909af5739c3563f40f4ad721ece11b7b82d117` |
| `docs/foundation/development-progress-2026-09-21.md` | 5272 | `sha256:c7f45e9a79e636856de53b418a6967894f82f9718111fb34b5847a4895b49cff` |
| `docs/foundation/error-code-catalog-v1.yaml` | 4094 | `sha256:c0ddfb5cf3ad060f6c9a02b488ea17f1e7f46472313d7c13b53211edf0209c77` |
| `docs/foundation/event-compatibility-baseline-v1.yaml` | 153902 | `sha256:c630c44ef169a6ac63ea4f9f21ca56e02514b0df364e4ce8850d0e013d58e311` |
| `docs/foundation/event-envelope-baseline-v1.schema.json` | 1884 | `sha256:b59f4bfe6a7683b28ff68eecff89751c8659974e81cbbdb34e9f392a7fe059a1` |
| `docs/foundation/metrics-health-baseline-v1.yaml` | 862 | `sha256:2383e0716f190932e5272b027abb89a7b1017f51587b9cd39c25c157e2fa670a` |
| `docs/foundation/migration-framework-baseline-v1.yaml` | 605 | `sha256:f5a72c2cc2f94fe1ca75fbbe3cea3ecd488499bb80c5c87537008c3294709a75` |
| `docs/foundation/openapi-compatibility-baseline-v1.yaml` | 9280 | `sha256:e31877a464f077c6c1d103a4028e73af23a56687733497a78e581ece9d16a197` |
| `docs/foundation/postgresql-foundation-baseline-v1.yaml` | 554 | `sha256:967969f145b63ff37a22c35511a91619b4d3a5d9680b160470318ca2c59df262` |
| `docs/foundation/redis-baseline-v1.yaml` | 863 | `sha256:1fa4c330d7adcbfb734a0407b12dbd53d4a20dbd99a4e98692aa956d17491975` |
| `docs/foundation/runtime-entry-baseline-v1.yaml` | 1799 | `sha256:944ee45965c4bad2bb2dfdb490d075e1c0dfce70cbce0c0af75ae49fd07ec2df` |
| `docs/foundation/s3-storage-baseline-v1.yaml` | 626 | `sha256:1852cd3c9ab4c2480aa2074c4e793a8ddc6b2e03aa61527818e15f3687959e72` |
| `docs/foundation/storage-key-policy-v1.md` | 1670 | `sha256:982cb27911fcd2ca5357c6f2e6b791b2b8c6b95df262d3f55dfa8a1d76a11dd2` |
| `docs/foundation/supply-chain-baseline-v1.yaml` | 409 | `sha256:747869879baf6ae2b5eb008e9e34e454ce81a8667d078c120eaa92dde45e9ae6` |
| `docs/foundation/task-job-polling-baseline-v1.yaml` | 730 | `sha256:ff2b61307d58360ec6b028359d0dd2c0ffc5a17cec038c4118622214058e25ea` |
| `docs/foundation/tracing-cost-baseline-v1.yaml` | 904 | `sha256:b208c59daf4d7872abdb9357324facb24358872b2bf4a61e8adf768be69f0222` |
| `docs/foundation/v2-directory-baseline-v1.yaml` | 1472 | `sha256:1686e460a8b9947230eb21090a01192ce58f2afa8acd2e4cb80b6492cefa0018` |
| `docs/governance/GOV-001-DECISION.md` | 3088 | `sha256:8f606f2257e485ee8f560a5671c2c734db7edcc69c6ed91af7e86ea983107b99` |
| `docs/governance/GOV-001-EVIDENCE.yaml` | 1254 | `sha256:0170a508c49d218e4a50f57e52eb0943ac975c5b7c69c329df1359a11f3fa414` |
| `docs/governance/GOV-002-EVIDENCE.yaml` | 703 | `sha256:4a28858d3164aef8409105ded3c19f69fa84fcd5258b0514781b7fe1f6e34643` |
| `docs/governance/GOV-003-EVIDENCE.yaml` | 734 | `sha256:464f109a2a55f2aa304a3c271f538c0745eee0f6ae70dec6a9b39cc4b1e138c8` |
| `docs/governance/GOV-004-EVIDENCE.yaml` | 1148 | `sha256:67c7f1eb874c022f7cfdbbbcde872fe64bdc0957d923c1e967b6f0ec7a9fee66` |
| `docs/governance/GOV-005-EVIDENCE.yaml` | 973 | `sha256:a69c6445fb9e32ad40caf59f8e534f685b65905a4dd044eb52e433f126e442d7` |
| `docs/governance/GOV-006-EVIDENCE.yaml` | 1075 | `sha256:50238a0c6dfa929660fc38fdf039810ad754b951422f916b9f204750287cd50c` |
| `docs/governance/GOV-007-EVIDENCE.yaml` | 1434 | `sha256:c511407c263def418cfb71a5cfd3d0a4eda81c1867248bd394658015e1a475cd` |
| `docs/governance/GOV-008-EVIDENCE.yaml` | 1106 | `sha256:e4eea57b8ec9f5dd355d49b8d2731f0e228c58a83cf60ae24f61972dc6457c06` |
| `docs/governance/GOV-009-EVIDENCE.yaml` | 1002 | `sha256:6856e3752c1bb84ca87150bd8a788ba7f3c90fde2c4a7efddb80b00b7f23cbbf` |
| `docs/governance/GOV-010-EVIDENCE.yaml` | 916 | `sha256:68d8ad9f80c743df6fcbc4c398832339feff1e626bee9548f73e5606793056aa` |
| `docs/governance/README.md` | 534 | `sha256:a0e6fd5884190083e92b7a4e4d41d49341203ad48b06fe51796bd57494d517f9` |
| `docs/governance/branch-protection-baseline-v1.yaml` | 672 | `sha256:b8c8b8947b18a8cc9993af9d61697cc850feb5dd95154574f42c3a053deff1ab` |
| `docs/governance/data-processing-policy-v1.yaml` | 2028 | `sha256:868621b08e2a97abeaa0f0f997698467e6a12579489c2910f5328f6dc90e7fe7` |
| `docs/governance/operational-targets-v1.yaml` | 2124 | `sha256:399e82dc1b7621197b6594055a7d0b86a231666a965a733877ea7b0d27191fd6` |
| `docs/governance/policy-card-baseline-v1.yaml` | 1876 | `sha256:5fae6f989b75902bc64e6df64d14a26c1ba34c5e2d6f47a9f5b06566131933b2` |
| `docs/governance/policy-snapshot-synthetic-v1.yaml` | 1035 | `sha256:fb11edebada68dc798dfcfe6977ae9702b5a246df97569ce43ed4d251e0d413b` |
| `docs/governance/raci-v1.yaml` | 7473 | `sha256:a063705f9e20fd227db2bd8eb31c881e5e4e6edfff822c29766e5adc8693fc79` |
| `docs/governance/real-account-dependency-v1.yaml` | 1294 | `sha256:9146da2c92044a544a48602500795de3521cb3a3c336749df4ded27edbcedc11` |
| `docs/governance/release-levels-v1.yaml` | 4129 | `sha256:01d5f73a4440f4f22c57c09056377d2137847ab101f8d2033cbb53f9055631e2` |
| `docs/governance/risk-policy-v1.yaml` | 10732 | `sha256:67a67eb01cf9fad8eee4fedd95221be7fb8489ba6de8f2e50586fc2f87df65c5` |
| `docs/governance/tech-stack-baseline-v1.yaml` | 4993 | `sha256:4b774bc96c42d7a63006df5bac115e9a50d552f14ae59924153eef9650958ba3` |
| `docs/governance/vendor-inventory-v1.yaml` | 1855 | `sha256:af084327509876d3b332b22162a79122702b240117ead564e8bd147bc9db327c` |
| `docs/governance/vertical-scope.yaml` | 1959 | `sha256:4a663d60207bb542f14d290b6a1235c046a5fa193df9f9421fa56be5d2f3ce52` |
| `docs/graphs/README.md` | 869 | `sha256:56407a8905d45c0244ff59f123edf536a876746d6a6356e2652354492a6ad1da` |
| `docs/graphs/v3-version-policy.yaml` | 607 | `sha256:ae33d260981bc4ee4af1943cd4521f4b002066f51bf73b113c74b8d55099deb8` |
| `docs/jev-content-quality-pilot.md` | 17192 | `sha256:e81ef7852cf98cc67f7ad42695f164c17c94011a1932e6ae0bc94669030874a2` |
| `docs/modules/README.md` | 219 | `sha256:948a873bda430e8923104be9e535ce44b2776f0602dee7a2fcb0ea6d067d2fb1` |
| `docs/platform-capabilities.json` | 20087 | `sha256:841983597b6eae9a33ad6965b60e5d7752d21db10bc1d6bbfbefb5d94e69868e` |
| `docs/runbooks/README.md` | 235 | `sha256:994005e3130cc7a3962801027699a693274b744b35934f262de13aad1cf7350a` |
| `docs/runbooks/account-health-and-stop.md` | 3376 | `sha256:60dd06977309f2a936d13c422163e6dcf805ef20cf5bafa3f4e7c25bcba88ba4` |
| `docs/runbooks/browser-publish-recovery.md` | 4436 | `sha256:b2392b6d294a04e97035d3f36da4adbe157483b451f3863843ab6e84d32754dc` |
| `docs/runbooks/browser-scheduling.md` | 5084 | `sha256:45a526a1f7335aac919cda7f93a9f8d62730891e895785535e1c0116d5a9f801` |
| `docs/runbooks/collaboration.md` | 1716 | `sha256:078777479e2463c6534fe1b746641046c5e62d71ae15e69050dbb8b9f7c4b5c4` |
| `docs/runbooks/console-identities.md` | 6164 | `sha256:f68cf6a4cc52ddb3d192682f9e4a8c6fe1fd3c737ac749c5089fd2276c3da871` |
| `docs/runbooks/foundation-bootstrap.md` | 2028 | `sha256:5cd7dc5cc09591b3641edb6495ecb2cc325edd40e19d4b119828cbed89c1d56b` |
| `docs/runbooks/media-reference-coordination.md` | 3788 | `sha256:b61f4fe7a9ee3c179acc1e573a027dbb2473596879fc2de1c11b8a68bf8cea4d` |
| `docs/runbooks/pilot-expansion.md` | 1720 | `sha256:2764191d18caea3a2e4ab120eabda47dda7f78fd49fa8a60965b006bb860f17e` |
| `docs/runbooks/postgres-worker-acceptance.md` | 3891 | `sha256:2892192b045f7175a94281e47acc4c3718168770e6b3a6a5fadbdde14533f469` |
| `docs/runbooks/terminology-workflow.md` | 3225 | `sha256:4d0e29409f960cde2a7bb7862a28ddea816f308b048e4cab3581c15ddc808a56` |
| `docs/runbooks/v3-orchestration-local.md` | 991 | `sha256:649efcfcb139cf680ed3d752c6c5a476db428b315d45b9bba8a7f586bab31dae` |
| `docs/runbooks/v3-upgrade-window.md` | 631 | `sha256:fce7e9df76e29576e5df50194b4680fa8d85b2802da89c38a0df58579d7be3a0` |
| `docs/runbooks/workflow-backup-and-restore.md` | 6666 | `sha256:758f17cede10e79928ade1c0a7c35d96f4245e055e73fd486e3b9cfd96cb986c` |
| `docs/runbooks/workflow-production.md` | 4896 | `sha256:1b2a35f39bf6c91f5bd0a4e0331059dda5b694d5aee7ba20d740a7cf56109239` |
| `docs/runbooks/workspace-media-backup.md` | 6266 | `sha256:92922c9113ea3c45bffec4ded2cd24a223f792d5ff0b7b99607431603f67c89f` |
| `docs/runbooks/workspace-media-registration.md` | 8767 | `sha256:b2e4e37a1158d160c204ac14a01ddd8dbbeefbde954dfc897a496cc5ae682403` |
| `docs/runbooks/workspace-service-composition.md` | 2708 | `sha256:c53630e694ecf38ff7673d7d04b4d964b128ef8412106907490f4f5891c9665f` |
| `docs/runbooks/workspace-visual-regression.md` | 2279 | `sha256:a5de313c8c853161c29cf049fd544df8de0246a08c7f379b311c375499b65b9b` |
| `docs/source-collection.md` | 4411 | `sha256:acfbf355ad23b2ae60a469a38c2a0aee5685e0ddfbeff1cdb5cfc42b9f657f7e` |
| `docs/source-library.md` | 7584 | `sha256:2b52ba8440c2f81f4a0a9af8b55778568473705326de6080e1555908afb10479` |
| `docs/task-registry-browser.yaml` | 43394 | `sha256:9bd737998201bb3be6ef5321808045b94de0875b121d9ed71cd2530026299dae` |
| `docs/task-registry-langgraph-v3.yaml` | 46389 | `sha256:91022f2844e0d72ffaf91985361277273ade824f2c75917689abf7dd5df2bad0` |
| `docs/task-registry.yaml` | 312265 | `sha256:1a4f2eb02e0ef02da3ad635fee48d85bf3c3e4385cb9dfa7056dcee2ee4c17bf` |
| `docs/tasks/ACCOUNT-001A.md` | 2866 | `sha256:f3cc7bdd40beaecaa73887bb4c5f1330c31abaad56f007ed9139cb8a4cf7d274` |
| `docs/tasks/ACCOUNT-001B.md` | 2771 | `sha256:76323898769d079af025973cee38ebb9c1f608a2468104dec0e6bda4a244c748` |
| `docs/tasks/ACCOUNT-001C.md` | 2879 | `sha256:141b354a33888d3022e678210d968ca961fe1b26fe924c97debb2be08961b654` |
| `docs/tasks/ACCOUNT-002.md` | 2744 | `sha256:0b40b7650f38ad00e2bf7d8bf7aad6b065aac943aea60e658c02f6b2bcc3e3e7` |
| `docs/tasks/ACCOUNT-003.md` | 2759 | `sha256:eb534ebfc13db65075da2d6e21a242d750c1685c79ca9afa1d85bd3c00805f1d` |
| `docs/tasks/ACCOUNT-CORE-001.md` | 5620 | `sha256:973891cd1d9b191330afa75d91e296d09373f6b561bfb958fb4e9f74cc231ea4` |
| `docs/tasks/AGENT-CORE-001.md` | 3634 | `sha256:0c0c2196243b31ad9d3b5561309810eb9b90cc5a5e1d10caf8fa63039fc97df4` |
| `docs/tasks/AGENT-CORE-002.md` | 3600 | `sha256:083fbd4452f6e3d9e4a62c6ac09884ca9b4a66bbb48a6bc7735495c113525906` |
| `docs/tasks/AGENT-CORE-003.md` | 3491 | `sha256:615027c8e813174cf61d3f4a382f19ae9a7aebd267847e6ed01e94fbc1a8b97c` |
| `docs/tasks/AGENT-CORE-004.md` | 3590 | `sha256:c4bdf51ee9ee32843ec273170f0a1491576292ba1036753744be2ce1d93e0f89` |
| `docs/tasks/AGENT-CORE-005A.md` | 4850 | `sha256:8011d1ff5947f266d4f3ed888f7beaeea82c8e44a222fab21d8309172fb858a2` |
| `docs/tasks/AGENT-CORE-005B.md` | 5037 | `sha256:91769299a8b9a65df4eee44043e90c952551f010f48749166ab84438ee3ee2f2` |
| `docs/tasks/AGENT-CORE-005C.md` | 5251 | `sha256:873a95aa4c0feed17c93db868ae4a6c747ddc8410a2617a85a172af4a618480f` |
| `docs/tasks/AGENT-CORE-005D.md` | 5084 | `sha256:f30956364c2ed2c7fc738f10ff1413e4bfbed5c17427441722b3f3956ef25b19` |
| `docs/tasks/AGENT-CORE-005E.md` | 4868 | `sha256:0b5a9b793eca928b49d30db01a3a622ffedfe21d03eadbfcd9f00cff6418732b` |
| `docs/tasks/ANALYTICS-001.md` | 5599 | `sha256:60a77f1b755056234518e6025d2153e7f96d44c874d74118ebb1a55f98fdec8c` |
| `docs/tasks/ANALYTICS-002.md` | 5545 | `sha256:e7912018443f90a91b1afec301b381ffbf66bebbfd172a8cef65dc7f5dd3118b` |
| `docs/tasks/ANALYTICS-003.md` | 6404 | `sha256:b3208ddaca30aa034da50af15c3ec8ded31b47d24a850327096e03d3dd491432` |
| `docs/tasks/ANALYTICS-004.md` | 4192 | `sha256:d3edc6485c8c1ef733b401d7510277780bb65c0b2781fb37f1c56d26792d7bf3` |
| `docs/tasks/APPROVAL-001.md` | 4678 | `sha256:4fa1207e92955b61890997830eca589d138cd3c2689a62b50620852a93df984c` |
| `docs/tasks/APPROVAL-002.md` | 4752 | `sha256:c4e112c4f381b2aa1266275a4d7785cd0b9e235794a06a757c3414fe3e78fb26` |
| `docs/tasks/BROWSER-A01.md` | 3000 | `sha256:f75d7d97343281f4d9f00900bc58cdb5aff3110fb4fb2ae90a765c365e12dcd8` |
| `docs/tasks/BROWSER-A04.md` | 3914 | `sha256:2281c6e2001746e09b0da18b1ffbf02decdb51ed3a5a66eac2e3f49081a062bc` |
| `docs/tasks/BROWSER-A05.md` | 3784 | `sha256:b2de64b492e59d36afb67eeec1d864fc94963b77804d3e1024f6e64943c1fbf7` |
| `docs/tasks/BROWSER-A06.md` | 3501 | `sha256:cf9cc5267e5e44871ad6aebdd0953495ee9a5fa7980b0d28acbbeb35e67760c4` |
| `docs/tasks/BROWSER-A07.md` | 4189 | `sha256:edf098c555a3a91dfa3560d004293e0b2d2a2218a56f71a365adceed362d8f99` |
| `docs/tasks/BROWSER-A08.md` | 4188 | `sha256:a6ac969803c7058ff7e9a055de40d570437224b631d945da907ff82af5cc9416` |
| `docs/tasks/BROWSER-A09.md` | 5311 | `sha256:c9bd2ca9c172955a9c7ba54c41bc4a8ff9a9e9fb7f4c230137fcc885540a9047` |
| `docs/tasks/BROWSER-A10.md` | 5274 | `sha256:48564c3132302bfd4778bcdf8d5f9691b0ac7a8aa02ef4ec7b58e32e6fe9523c` |
| `docs/tasks/BROWSER-A11.md` | 5758 | `sha256:a21988c7729ca369546cda2c2d0f51b53d9d2c0df5f8e3ef23143a9b0b561c8c` |
| `docs/tasks/BROWSER-A12.md` | 5084 | `sha256:cbe6b9ad6001337f317f29e87dc2d6930ad78933070132593c886f2df645e5d5` |
| `docs/tasks/BROWSER-C01.md` | 7026 | `sha256:11a904659debbccd580328f2d83e388813ab209f46c31e75364d17fbef968a33` |
| `docs/tasks/BROWSER-C02.md` | 8877 | `sha256:144785072bfaaded2cae38900d37d5697582b2426771b385cceb3e0b54c650f0` |
| `docs/tasks/BROWSER-C03.md` | 7741 | `sha256:6ee04eb4da8a6198f794a18900b96078bc4d460f9fe850331ddd8f7ed33dd711` |
| `docs/tasks/BROWSER-C04.md` | 7166 | `sha256:0abbceaacd2f9c8a298778aaf1c26c54cb94301d6f6e798954e842dffe5fac10` |
| `docs/tasks/BROWSER-C05.md` | 9598 | `sha256:150b35950877d8375e0d8cca5dc398d5d68a6a3f02e059bcf683459a391b2118` |
| `docs/tasks/BROWSER-C06.md` | 8108 | `sha256:bcc2ecfbcc5eeea34182bc00f82b94c129129ad6e2374e1b44b6ece77f72aa9d` |
| `docs/tasks/BROWSER-C07.md` | 9079 | `sha256:ca2a79594e6d1f915b4b5c9a10d7891978816b9c6e881be3eb82d889d5201a36` |
| `docs/tasks/BROWSER-C08.md` | 8277 | `sha256:d9f11fdde8aa15079a21c5d9378302170de64fc7be0774ec4a266962b6cbcdae` |
| `docs/tasks/BROWSER-C09.md` | 8892 | `sha256:2b02c02bab87dac311ad68c8826311ff7527f767651ea4a81483b2b07064c4c9` |
| `docs/tasks/BROWSER-C10.md` | 9196 | `sha256:9797b1ddcd30fa4db1105344f705c9938ee00d6784d66f848ec7170b90873935` |
| `docs/tasks/BROWSER-C11.md` | 8773 | `sha256:dca0a646656a4ccc0873e2a17aa701da3a9cb637557ef022d6f9a73b2d5e7bdb` |
| `docs/tasks/BROWSER-C12.md` | 7343 | `sha256:07464556f2cbf16770388a7de8d476bd008bf22cf9b27dd97996fad300e112e6` |
| `docs/tasks/BROWSER-G01.md` | 3846 | `sha256:bbc85ee9262132d55a5b1bdb90ebf73055d3a6f623c9bb1cbbbca7f3e4147f74` |
| `docs/tasks/BROWSER-G02.md` | 4302 | `sha256:68aae567c92524b839de2244a5c8ed0213b7b70c4397e4c66609e5130565cfc9` |
| `docs/tasks/BROWSER-G03.md` | 9792 | `sha256:b0d0f0fff32a6b903661835a6bef687330dbfa0755bb4350d7e4b3f4dc760a93` |
| `docs/tasks/BROWSER-G04.md` | 3857 | `sha256:bab369dbe2e215e3d09c090a2cec96c353ae7a3ff659682c76d51c14e2ca1ef0` |
| `docs/tasks/BROWSER-G05.md` | 2113 | `sha256:4ff876ff44c6e4c5fab3ac3a833c2322730cd5ef24bd2e11a7b1215e489c98de` |
| `docs/tasks/BROWSER-G06.md` | 2563 | `sha256:1a287f31b15b1abedd6278e260583dcbb5009fb637ea7ece55c578a52ac0b29d` |
| `docs/tasks/BROWSER-G07.md` | 2564 | `sha256:1750ed7a5050c3065ed24a5046a6f38d7d055b2c96e2324f513251280edf315c` |
| `docs/tasks/BROWSER-G08.md` | 2289 | `sha256:3e4f414fb3dfacc67442fc9df724b2474904aadcf642b261bdf627ef5fb110cf` |
| `docs/tasks/BROWSER-G09.md` | 1859 | `sha256:eee3d5f002fa4ad64115fb6e63b93bfb6fff24afa836ad714f21f4577ec93f37` |
| `docs/tasks/BROWSER-G10.md` | 2168 | `sha256:c56559a521ae75ad0f4f5f83831924cf98c4f45a4db5400dc1e0c70ac298a7d0` |
| `docs/tasks/BROWSER-S01.md` | 6955 | `sha256:894b5fb73f27a763125184add3642891827ddd9161614dc2dbab0a02410b42b8` |
| `docs/tasks/BROWSER-S02.md` | 8086 | `sha256:47ba9c62169c8a7da3482ab2593c31f73919873de80788fd29cc7e3791fb41f3` |
| `docs/tasks/BROWSER-S03.md` | 7588 | `sha256:3be4259a38c58d42ba05eb296b5aa1bb0377ab5a5254277a183889fa4dd22489` |
| `docs/tasks/BROWSER-S04.md` | 8416 | `sha256:fe7e057e13c07cdadeb86cc53b66024517f261a604f3340921f0d95b0d5bc5d7` |
| `docs/tasks/BROWSER-S05.md` | 7218 | `sha256:e0ab754c6c362eeb1aa877ec5c8f76d93ce4326a9ef6d9f877c749011eb659b9` |
| `docs/tasks/BROWSER-U01.md` | 3517 | `sha256:4875e9d4478d21d813cae942d52835ecfa9c6ff22501e2056834b2bc174ec58b` |
| `docs/tasks/BROWSER-U02.md` | 4761 | `sha256:3827a239a79e2abab0fda962592de91601d853ed48358e25b892599fce2b39f5` |
| `docs/tasks/BROWSER-U03.md` | 3963 | `sha256:b380fd2615c9c82adbc77e4f909c4b70044db1fd5c7c05c5afc7b68c44dd9c74` |
| `docs/tasks/BROWSER-U04.md` | 3676 | `sha256:e9904f519cd251cace711a2dcca0f1deb36a11778ab5705ece210506c93bcaf4` |
| `docs/tasks/BROWSER-U05.md` | 4169 | `sha256:5fa7c51bb237cb6df9bb293500f8384d54e8b614fa59fd123e0b3b7f8596694e` |
| `docs/tasks/BROWSER-U06.md` | 4204 | `sha256:80561bffe85545a08dd9ff7aca3e0ef57f81b4917d9e1f1d111934586f1a59dd` |
| `docs/tasks/BROWSER-U07.md` | 3439 | `sha256:fdd9ab4006356ae25181a63a0d75bb528d8b682d485dab2512b92d7f0b3e6913` |
| `docs/tasks/BROWSER-U08.md` | 2706 | `sha256:a80904ee9d5189bb52afd7a91a2ae313afff57d479384e4abacfbbb749394ab5` |
| `docs/tasks/BROWSER-U09.md` | 4042 | `sha256:b3e2a821b37b5aed084630d9dd436e5c0b9c28278db3d70cba2a2fc386bfdcc2` |
| `docs/tasks/BROWSER-U10.md` | 3537 | `sha256:120fa41e9017efa56c3dc132b12a7db046f959f78289b72ac457a85c31a8070a` |
| `docs/tasks/BROWSER-U11.md` | 4753 | `sha256:872ecf7ab269320a8e8b007bc353110a91c2f6b11fb535977a06595d13a21349` |
| `docs/tasks/BROWSER-U12.md` | 3191 | `sha256:5271e9c21e0ef2aa041922ee0392eec2a032d873bc0aeaa9cdc5c2f1dc484627` |
| `docs/tasks/BROWSER-V01.md` | 5402 | `sha256:1b008c2011eb542b7757be87d03c5d5e7c5fec0668ad0363daff611e9db974fb` |
| `docs/tasks/BROWSER-V02.md` | 4693 | `sha256:a5bbaed22f5d53db8a20d26a7b5a2ed5dcf32b99a827932855a13a7c02badbb6` |
| `docs/tasks/BROWSER-V03.md` | 5980 | `sha256:05ae01af61d3dc4dac2460659bb32ca827a7170de99059eebaf61c50d709ca9f` |
| `docs/tasks/BROWSER-V04.md` | 7714 | `sha256:ab661816e269a8610edbd47cf4859fd1d2a43a117902003a538f87cb2e1cf5d0` |
| `docs/tasks/BROWSER-V05.md` | 7125 | `sha256:2942cb9c8fe71e0adfa3212f94b291739779bf144b19c9976d2a31e0dd403752` |
| `docs/tasks/BROWSER-W01.md` | 4349 | `sha256:0a369a04486f74886ccf2c975097fb42414ee9359e4b15d7ffdc4b0417128c84` |
| `docs/tasks/BROWSER-W02.md` | 5822 | `sha256:7c6434784b6e1c13c33f3547dfdfba3d4a4fa0df24aa5af18961d05a1cc86006` |
| `docs/tasks/BROWSER-W03.md` | 5784 | `sha256:0237a0a532a338cc0fdd427daa7cd3c320cff487569e8c2ec0a9ef8e4d0cde9f` |
| `docs/tasks/BROWSER-W04.md` | 5607 | `sha256:492e16b6af6d40568c8a197e12e298f1885a38730addd7bed68f504c287228a6` |
| `docs/tasks/BROWSER-W05.md` | 6087 | `sha256:acd08c5d8d396d6c6290b3551d479c66b9f675f406929147a20581519d950bd0` |
| `docs/tasks/CANON-001.md` | 5098 | `sha256:f540c1bb7e7bbcc3d0b59792c45ef1f7fbf14aa73a5d38c84ba1ced3f7cf743d` |
| `docs/tasks/CANON-002.md` | 4156 | `sha256:d9c45abc226e4ddc76e0e31169d36eb9c8d4dd3d704f435084bb997c6a02ccd5` |
| `docs/tasks/CANON-003.md` | 3756 | `sha256:eeef0989e51f9f1b4008448ef1cebff2a596a665348278051e3707de2a156bb4` |
| `docs/tasks/CANON-004.md` | 3902 | `sha256:5bd215c758cd2ee79fab8b64c727823f4ae57863cf95463b59d12486e53deac5` |
| `docs/tasks/CANON-005.md` | 5554 | `sha256:e14f682da5f5e16839364cddd71b865cb9d81388e56cb0f47e56afcf60be2961` |
| `docs/tasks/CANON-006.md` | 5794 | `sha256:2ee98ca643f2efab02f3cdf34d01a176f63b1163bec07f063d3b947b6eefd3f6` |
| `docs/tasks/DIST-001.md` | 5790 | `sha256:954096f67b59fec9a2f31460ce7393e5f20990c57adbc9e898d21cbb33e0fa47` |
| `docs/tasks/DIST-002.md` | 3635 | `sha256:31a445ccddb25453857d3a179737b484e5b7d599568062f021779f9ad732a84b` |
| `docs/tasks/DIST-003A.md` | 3742 | `sha256:512a70d7e3a5f5806e33f85e392dc2a0389630cfb47d8a7ca991b14affbe425b` |
| `docs/tasks/DIST-003B.md` | 3765 | `sha256:8d2a13e30968b4537d22c209edd3234a51d727f22f5c1e52d6ba35a6efb2c475` |
| `docs/tasks/DIST-004.md` | 3799 | `sha256:470454961988b40b4611adf6beadfead977acf7434cdef01a2a887438e3580d9` |
| `docs/tasks/DIST-005A.md` | 3570 | `sha256:50412d5676f3e396f63a12e1cdc378a67eefeae7f6a75d0b026facdf58d95782` |
| `docs/tasks/DIST-005B.md` | 3460 | `sha256:6ec8c9823d3be0569c7db2878187d51c3ab1244555dfbc2b7fa3b9195c61498e` |
| `docs/tasks/DIST-006A.md` | 3605 | `sha256:18cde9881acc6cab4b53da3ac8923dd18c4726ebc576069949c8e512096aab8f` |
| `docs/tasks/DIST-006B.md` | 3464 | `sha256:118a695e94a913b370a654baddea98164f96e867a221f8b0ba0dd3bdf4ec242c` |
| `docs/tasks/DIST-006C.md` | 5079 | `sha256:67053d741bf242b7579714ecae85c9234b4a643f7fc7c0c9f71a03cf3c6c7157` |
| `docs/tasks/DIST-007.md` | 5141 | `sha256:3d4436a8c1f56c066f454c994f395221ebf19a82151b3dd7217ab2cf843e4f3a` |
| `docs/tasks/DIST-008A.md` | 4843 | `sha256:ea6ab42dd4ad7d16427e4d761095d9720841961b9e8b3c3e909ebb2833904c2d` |
| `docs/tasks/DIST-008B.md` | 4840 | `sha256:b1a5c8bfb3068a64b3e97ebcbda4ae07254f8f0e2f5b5032a2198ca64df6c907` |
| `docs/tasks/DIST-009.md` | 4997 | `sha256:4cbaa412627fec707201ed94973aa5eb02f4f2a5c3e44cfb67090336c3b2dd2c` |
| `docs/tasks/DIST-010.md` | 4879 | `sha256:ec12dff6314635281ce6cf0c9084bdb4577959b3b4e334faa0d803f698f2f4a7` |
| `docs/tasks/DIST-011.md` | 4980 | `sha256:8f56bd46c053267c96edf8098cd6e717a053814e2d16f03c9192da5d728e8145` |
| `docs/tasks/EVAL-001.md` | 6070 | `sha256:fb8b239295312689a011f4b77baf25d79242f8a58096205eb0e59e0ec0e21794` |
| `docs/tasks/FEEDBACK-CORE-001.md` | 4076 | `sha256:d2d6d0e510b697968a988bb06249133e4624e92450425081d2e049c8c1659dac` |
| `docs/tasks/FEEDBACK-CORE-002.md` | 4945 | `sha256:d9661116c5bc7d33982fe57c8f697388b7b9d19df9a59d6f8aed0c483948f485` |
| `docs/tasks/FEEDBACK-CORE-003.md` | 3784 | `sha256:31bb265996d5db316125eea5da1e064150c1ed81259323444a562b5402f9ad01` |
| `docs/tasks/FEEDBACK-CORE-004.md` | 3576 | `sha256:f4a9918ad8844bd5757a545ec553a87b06af562f6642adbdc3e133d72e50129f` |
| `docs/tasks/FEEDBACK-CORE-005.md` | 3795 | `sha256:4b3eaee274e199e7decd5d24dcc128efde00a8fa046393f031ef0d6a7096c94c` |
| `docs/tasks/FEEDBACK-EXP-001.md` | 3432 | `sha256:560db4b9917f8ddfc61c2fccf1101970d0257eae95f364bbc5852cd1e5556cd9` |
| `docs/tasks/FEEDBACK-LIVE-001.md` | 3069 | `sha256:7ba6a08a53424fc18e469ab17a6c6f7c823f031ebfc3db902fa6d7c356c2e2e1` |
| `docs/tasks/FOUND-000.md` | 6647 | `sha256:05fd7cbe786cef40c47a63fbfdb39dd7d943dd33eb8bf9ccbf4c0fadf1eea0d1` |
| `docs/tasks/FOUND-001.md` | 8058 | `sha256:63b947c1dac0443c7e520247c175d7ed633da4b35236a341d11a6ccd4c03388a` |
| `docs/tasks/FOUND-002.md` | 6740 | `sha256:8f778d6d3fe20e110e6d61ef0ffc37bef33d4e07ee2640a00bbe63a291147ed7` |
| `docs/tasks/FOUND-003A.md` | 6548 | `sha256:30a53463ce3c340a92b02c63a55af1a78cdadde81a53afb70da9c27016a4e535` |
| `docs/tasks/FOUND-003B.md` | 7068 | `sha256:9605229bc964826c55cb7cc7857641b7152ec4bb870dfc166072f3d5f2b11e6e` |
| `docs/tasks/FOUND-003C.md` | 4500 | `sha256:44dbac57f7b6b8d37a45a844e106d38f4b7f3afdde2f08103d526fa77a255d00` |
| `docs/tasks/FOUND-003D.md` | 7511 | `sha256:97ceb7f226e1b604d82a9fd0591e64569995605398592546091013421f77bdc8` |
| `docs/tasks/FOUND-004A.md` | 5649 | `sha256:d071cf4bd0ac8d3d711dfc0f7edb2c255ad22a74f8e43d5c8d90c2ab4a7f346e` |
| `docs/tasks/FOUND-004B.md` | 6918 | `sha256:d0c7d570ba275003a1c752af3bcc656e4c72f5b1036cf1507d1a617911d46cde` |
| `docs/tasks/FOUND-004C.md` | 6518 | `sha256:fb00ec9776456a75d8b6b802bb7b047930c0f84921ef28d83aee2a71b274267e` |
| `docs/tasks/FOUND-004D.md` | 6560 | `sha256:a3231b8ea8d55e73df902dd8e41998109323ae8dfa2ce595173068b14611cc39` |
| `docs/tasks/FOUND-004E.md` | 5053 | `sha256:8c27b503b780d90a515b1a628e6b0c510072960adc9ec7c3a77e9cdb4b05affc` |
| `docs/tasks/FOUND-005.md` | 8343 | `sha256:18842c47953b999ae15fff3880518db1a252756efed83c98c382ce0bf7c87a83` |
| `docs/tasks/FOUND-006A.md` | 7466 | `sha256:1ca94c370e7f9d4fff62c59946ca2679b47eeb89e84699bd68e9675ec7b8f894` |
| `docs/tasks/FOUND-006B.md` | 7487 | `sha256:3332fe8a783524c8cfe7df5db137012fb1780b1f30ff5c61bda0888d466cdac8` |
| `docs/tasks/FOUND-007A.md` | 6119 | `sha256:47b7651b2b8aec69f3bfb7503554aca552c0c80b4a0a9edf0b6f34aef5157429` |
| `docs/tasks/FOUND-007B.md` | 7170 | `sha256:4d4d2b95f660ff4587a5645dd90f1d28cc334050d3e93dce45487630a94baa92` |
| `docs/tasks/FOUND-007C.md` | 4640 | `sha256:deee0c1b1538856a1a78b4cb9ce231605b2e2ee6062bb769c4943370c3ff8b4c` |
| `docs/tasks/FOUND-007D.md` | 9745 | `sha256:ac0a4eb9ddfe5cc43de6a60f961942e4c2048f4498ada056826934ab4297ed5a` |
| `docs/tasks/FOUND-008.md` | 7020 | `sha256:f2b80ed24af4ef8b53166e25c2edcf9134bb4e8b41881e0366f3fa4c388511e8` |
| `docs/tasks/FOUND-009.md` | 6171 | `sha256:6da3f400f6cf93e0b18d64f59173fd1064bd9cd34d653564375c134f8ac30321` |
| `docs/tasks/FOUND-010.md` | 5416 | `sha256:a5c6ec97710d63c07f367e443c7a3d760939b32f029aebf249f9f288db75af19` |
| `docs/tasks/FOUND-011.md` | 4372 | `sha256:f03b621bcac0e74be58d571017ff18d6cc7b0625ef064b58cf4cc201ee7bdef6` |
| `docs/tasks/FOUND-012A.md` | 4867 | `sha256:6d2ce1e6f32ee5896dd0f1cc913adccc79b53d07f15c5fd9304de1edd6f5c9cb` |
| `docs/tasks/FOUND-012B.md` | 3672 | `sha256:96127e5cd3a3b999a403318146f8a2d8a1cae6cb29057cb690f6169ca56f03b3` |
| `docs/tasks/FOUND-013.md` | 5264 | `sha256:37253377f5b033b6e87076d6e0e35c7794c758b4c06e9c254f6497ee939cd647` |
| `docs/tasks/GEO_CONTENT-001.md` | 9618 | `sha256:e6b1cfc76cbf6b11c2351359dd7440a5712f23cbaae0c326c79067a99a85cabd` |
| `docs/tasks/GEO_CONTENT-002.md` | 8014 | `sha256:05cc93063688d9f7bfca0c6426b08173f82c2d2f79400749b49f650fb9403a83` |
| `docs/tasks/GEO_CONTENT-003.md` | 7649 | `sha256:da269d39640bf0ea113cc7a1a6d5cfa307c67072a65274625e672ac3f94724bf` |
| `docs/tasks/GEO_REGION-001.md` | 7402 | `sha256:64a611f864af66628645bf2683774fc27ff15af0b92249afd1a04108d2f89092` |
| `docs/tasks/GEO_REGION-002.md` | 8347 | `sha256:8837a5ef6deb19b05b818e0e944ffdc428f97417f01efb587b0ef1bda5fdbdf9` |
| `docs/tasks/GEO_REGION-CORE-001.md` | 4901 | `sha256:ae151d95d2e7ec4c206ff81d1e02befeb8dd5f96425daf7629846610525e4469` |
| `docs/tasks/GOV-001.md` | 5313 | `sha256:203df76c098949794baacdc0d7c290c23f61984980af90d570d3237a0241f283` |
| `docs/tasks/GOV-002.md` | 4994 | `sha256:9457b37c56e1a9a83b1940269566b1a235ab7a6363922871b82728e51bc3fe8f` |
| `docs/tasks/GOV-003.md` | 4282 | `sha256:219a038867b3c58190d5bfb4f3e566077a2a18db4af14b225edd005eb75d0790` |
| `docs/tasks/GOV-004.md` | 7346 | `sha256:ee226889a7bca108c019487ec8c14d198d787b9d4397693c2f0ebb3606d62b51` |
| `docs/tasks/GOV-005.md` | 5454 | `sha256:18ef94be311d1eba3e5c7b7d02233d63bd9e1810fdf16cfc7aea637275ba86a2` |
| `docs/tasks/GOV-006.md` | 5311 | `sha256:95dfc97932cd8b25bfd69a943b128609c5594741c3d4e840903455e6e2268589` |
| `docs/tasks/GOV-007.md` | 4599 | `sha256:eb739ed812cfb6c69fce44574b1a0b2107fcdc003636d4a9c5fc535353c6fb2b` |
| `docs/tasks/GOV-008.md` | 4484 | `sha256:1e63e9c81f756c193bc3843986e2c2ef487e7c5b95026fe0490a33a79d4efa21` |
| `docs/tasks/GOV-009.md` | 4353 | `sha256:651d196638c5673012c187a4a6acacce7509ccf9343dabdd78484a696caf7d07` |
| `docs/tasks/GOV-010.md` | 4354 | `sha256:0fb5cb38a63614ccd6221aa12a458be717b658d83e289cdd976ba6c3070bb9bc` |
| `docs/tasks/GRAPH-CORE-001.md` | 3643 | `sha256:4f2ac40df9aeb12ebbd8ae1695c5c914d84aabd9489930bebdfdc9ffeb6b7f03` |
| `docs/tasks/GRAPH-CORE-002.md` | 3709 | `sha256:fc8cd6d8e60ae152387ce5706966bbcfb4b2393243852f55900a71c0ae5a237f` |
| `docs/tasks/GRAPH-CORE-003.md` | 3671 | `sha256:4d4e3645c5ddab05a13d163216473f93fb647754d3d485462d83cfb2f7055f36` |
| `docs/tasks/GRAPH-CORE-004.md` | 3633 | `sha256:51f3292623b2aa178af31c56d87f2bfe4126b49bf3f39a18fbab6bf1f42566d1` |
| `docs/tasks/GRAPH-CORE-005.md` | 3647 | `sha256:5d7ece37a4cbadef186dd6f7808db40d18acfb2e577741bc29f5ae773ab82d00` |
| `docs/tasks/GRAPH-CORE-006.md` | 3667 | `sha256:8542deb866e17aa324fb6a138db5c6ae0d14240ff9f252dba9e8b2e1ee45b1e7` |
| `docs/tasks/GRAPH-DIST-001.md` | 3685 | `sha256:e487fa27b9759b6b0dbf71da8700c0b7e3ddfc9c47e80028cf082388f88bc8ff` |
| `docs/tasks/GRAPH-DIST-002.md` | 3623 | `sha256:7f44967349eed9421a796fda13e64b928af1c7cdeffacf08917626144903a8a6` |
| `docs/tasks/GRAPH-DIST-003.md` | 3627 | `sha256:d383c208dcde0f087d6bf6d17c65619bf35a54094cf60ef542435c0b8f21185e` |
| `docs/tasks/GRAPH-DIST-004.md` | 3649 | `sha256:a103824e575264cceb1496427a9f7a8a362a4f1bbcf75eddd509b16f174786f1` |
| `docs/tasks/GRAPH-EVAL-001.md` | 3666 | `sha256:649baf6c56843219f8c625bd1d2eaba67fee9336f3d2f810c1b83346a65ecdcf` |
| `docs/tasks/GRAPH-EVAL-002.md` | 3630 | `sha256:4b141daafb4b521dd897f7a30e0d0922f762e4f01f2bb121f1aa6780bd521ba4` |
| `docs/tasks/GRAPH-FEEDBACK-001.md` | 3668 | `sha256:a2a97a1a42825dc786312b1a8f3cabd4514f03376ad60da07e203e2772334812` |
| `docs/tasks/GRAPH-GOV-001.md` | 3610 | `sha256:79b8c34a483d754df1d6001530767674d5cdaa01a81a4bb61c8dc86ccfc4aae8` |
| `docs/tasks/GRAPH-GOV-002.md` | 3660 | `sha256:0153584fa753fad295b669d5a340a9c86520f3471062ea1258da32f36f574527` |
| `docs/tasks/GRAPH-GOV-003.md` | 3702 | `sha256:b8baabbff60c1d52a8f6302edb4e7e90b7e3367754d8f7c2ad87e2ce2f47c272` |
| `docs/tasks/GRAPH-GOV-004.md` | 3652 | `sha256:473bfd8d364bf60e8af6abdf75166f2876506be7db784e4dcab4549b777e889e` |
| `docs/tasks/GRAPH-GOV-005.md` | 3664 | `sha256:ef1afb110bb07f1cdcfc0c71f1bcfeb2c913231324f4f05ebe61436bf281c7fe` |
| `docs/tasks/GRAPH-HUMAN-001.md` | 3672 | `sha256:73c9e4a335729862087f0685a35e8493b56cd1fa6ce7a5dfe4103f7ad9a8b0c8` |
| `docs/tasks/GRAPH-NODE-001.md` | 3665 | `sha256:cc96bff77fdb737a9cf5a16923dda37081b92af3723318b004811f9121a74ba3` |
| `docs/tasks/GRAPH-NODE-002.md` | 3649 | `sha256:9f596f7a6baa3054652c95546f53d4b5ec302b6e591c31d4284788a9af37eaf7` |
| `docs/tasks/GRAPH-NODE-003.md` | 3661 | `sha256:dc97cb15b967cf9008d64b2afd56eb288b0f3caec3e11db9cf67f4bb6c431503` |
| `docs/tasks/GRAPH-NODE-004.md` | 3659 | `sha256:7b5b1a29bd2771d31d0b3d6ac7df763a10eed3b4cc581ef1cc9fa0821592e76c` |
| `docs/tasks/GRAPH-OBS-001.md` | 3665 | `sha256:3008e480b47a20211d680b06c34cd8a0fd005fb73808567cbf4f2b2f3971638b` |
| `docs/tasks/GRAPH-OBS-002.md` | 3633 | `sha256:848723e8d9902b353ddcdc729abb1b5d494e711c6257fc64bf49332171ffe993` |
| `docs/tasks/GRAPH-REPLAY-001.md` | 3691 | `sha256:1e7e758e24958e646a808bf537f6a7c83dc88051299747125938f916decef54f` |
| `docs/tasks/GRAPH-ROUTER-001.md` | 3669 | `sha256:0db28804e502159b098c5b2af24f20f064990df6627f0f97b2dd35a9b520332b` |
| `docs/tasks/GRAPH-STATE-001.md` | 3650 | `sha256:645a53c4635d2c0f96c3519e3ffb11656245e91e709b110f013190224cc62e5c` |
| `docs/tasks/GRAPH-STATE-002.md` | 3682 | `sha256:41f61e4827e9af96880d8580132ef07e0c225abf5ca302465d31872c8831c075` |
| `docs/tasks/GRAPH-STATE-003.md` | 3638 | `sha256:46db47cc31ec144bfff177494964fa277cef34266a422bc00588f6092379af5f` |
| `docs/tasks/GRAPH-STATE-004.md` | 3634 | `sha256:3b411651e3eee19ed51f7749222f0e907e3d31f0f45c17874b4a23cc5d2e4841` |
| `docs/tasks/GRAPH-STATE-005.md` | 3632 | `sha256:cc6319091a900fa473c50ef4a444cea017f2356cc82551ca284a546393c3568c` |
| `docs/tasks/IAM-CORE-001.md` | 4876 | `sha256:40f2e797a6a39209efaac7f84f0605a1ce1d72b6cb8a0c27dbf9fdfdffb6f4bd` |
| `docs/tasks/IAM-CORE-002.md` | 2691 | `sha256:cddb894899ef104174548de60ccc08e9d8b2c10f2f2e47b4859c81be539ca829` |
| `docs/tasks/KNOW-001.md` | 6313 | `sha256:6a496ccf494fbe2438dc4b18d7a1ea16c364532c1b9b44d11bf953fba6c898e5` |
| `docs/tasks/KNOW-002.md` | 5221 | `sha256:167478e3a5c2335fe04ec3f225077381a426f87df217db8db16f14fc07c614d4` |
| `docs/tasks/LC-MODEL-001.md` | 3637 | `sha256:b253131a65480f17f510afe88bd44f2c68f7afd28025ea3814ddbabb71a9fb64` |
| `docs/tasks/LC-MODEL-002.md` | 3613 | `sha256:05005664f0b5ff3085b252802d82d4d0ad11964acedbea6f037376d57bfc4b6c` |
| `docs/tasks/LC-PARSER-001.md` | 3642 | `sha256:e5ef05a07a169c1d585b3a1a36106d0dee3156f9a0848d65f7121b36c4ec5c76` |
| `docs/tasks/LC-PROMPT-001.md` | 3628 | `sha256:3d6be07a16e4da27491109e25e0b593ed8de35d280bfe0ae2bc02a1fe6f2e47a` |
| `docs/tasks/LC-RETRIEVER-001.md` | 3651 | `sha256:463e2e2f1908e4f5717a7b8a8216e51d0f49d6df1787971e0f2f760b7084e061` |
| `docs/tasks/LC-TOOL-001.md` | 3648 | `sha256:8a6b253c97143b7b9adf2dcc1a288e7dbb42dcc440adc8c6ea6e5342d80036f8` |
| `docs/tasks/MEDIA-001.md` | 7324 | `sha256:7c8c6444fee98cf93a4db49d66d73e67ccf66293cfd58c1c30b5a3252e972c76` |
| `docs/tasks/MEDIA-002.md` | 7130 | `sha256:9146df6dabfc8a45295cf5b7d0b417757245a46c673d05ca5b9aeeeb6e8c803d` |
| `docs/tasks/MEDIA-003A.md` | 6671 | `sha256:bfe7d14f2b969d00d0dea6566412257073b436ba1feb746783d1b296b6138a28` |
| `docs/tasks/MEDIA-003B.md` | 6697 | `sha256:03ea4ba5e1a936c938e9d2d9b2615e6afc635fe30f8366496b7dc1a96fb7accc` |
| `docs/tasks/MEDIA-003C.md` | 8721 | `sha256:85a78af74ea3db2f2af39f6c88ef4c418eef887a88757b29e5dd07384dcb9456` |
| `docs/tasks/MEDIA-004A.md` | 6495 | `sha256:3406777068e257b56ce3a609b274965ba3e57e4cb1a4ccbe0c8189359c214499` |
| `docs/tasks/MEDIA-004B.md` | 8277 | `sha256:0b78ceabfc651f624b9cef37da542e4526ba6bc349eb0be19ebe21633eecdeac` |
| `docs/tasks/MEDIA-005A.md` | 6129 | `sha256:d91e00ee343b2e39e10d0bf7022317858d7ae504c36b2c7aa872bf7e2db931ad` |
| `docs/tasks/MEDIA-005B.md` | 5322 | `sha256:8ad769abfac435c447be5c817b5e9194de33ec41e99555a9b79973f61aef04e0` |
| `docs/tasks/MEDIA-006.md` | 4790 | `sha256:5148916ada30e1b691051eef8059e03800d2299b18fa61d5e1640baa4a1b44cc` |
| `docs/tasks/MODEL-001.md` | 5619 | `sha256:314e3abc75e0d2bd86dba9cf989a51ceda86a7fb972988d31ce4fd8c61459a92` |
| `docs/tasks/MODEL-003.md` | 6045 | `sha256:d65a4dea110bb89213ab15deaf992454967cf7ee4ed4c5f6a8082f3a64c94cac` |
| `docs/tasks/MODEL-CORE-001.md` | 4566 | `sha256:d8b84265a96a874a6c43b5caa81e89edc60e87ef3c634c24548c40c4b5be7782` |
| `docs/tasks/MODEL-CORE-002.md` | 5501 | `sha256:b7399e9bfda059310aafad6706a32e9fb5d4991ecb6c82d584381b25b9ee3547` |
| `docs/tasks/OAUTH-001A.md` | 2870 | `sha256:7bb838cfca960a2d51c76fa7eea902c08193c37be43b36a49f19f70a73cf6944` |
| `docs/tasks/OAUTH-001B.md` | 2872 | `sha256:2e4a64fb7e08230a6223985f7611d6271069b33f40d450c5178f5d09e65d4d8b` |
| `docs/tasks/OAUTH-001C.md` | 2816 | `sha256:958befa8f7e20d43d8b40d5a4efd7bb95aeac047e9c60578d6593c3a5cc553fc` |
| `docs/tasks/OAUTH-002A.md` | 2814 | `sha256:c00e3f0265e317022be8c4bd5a40ed17ad3dcaad14bf314bf91cd4b5b7925630` |
| `docs/tasks/OAUTH-002B.md` | 2793 | `sha256:24673d157c567c12e4c06edebe357d6e368f65d678bf8b888ae9fd7bde139a88` |
| `docs/tasks/OBS-CORE-001.md` | 4398 | `sha256:260c8d62bc932a565dfc91fc31c8148fec5e9088ec299cf180b3e05ecd688853` |
| `docs/tasks/OBS-CORE-002.md` | 4279 | `sha256:361822a3408363cfd72b554fbc9de9c66001da65d10ec9b70d96ae8b6ba04dcb` |
| `docs/tasks/OBS-CORE-003.md` | 4291 | `sha256:c5767bdb8eff0d7aa47a893ef71a41372da6600232ea871d8ef86982fd396859` |
| `docs/tasks/PILOT-001.md` | 2539 | `sha256:5f523de06106510152b700c173c9aabb36743931ce3d8ddc69560cc20a1ef18e` |
| `docs/tasks/PILOT-002.md` | 2597 | `sha256:dbb629638cbaf1233d9e703d5799c03377ae72524f8ddc9364449a39d82963e5` |
| `docs/tasks/PILOT-003.md` | 2545 | `sha256:09097c271555bc8b998b5c979edb9bacb6769389307003b49440cb72e76961d3` |
| `docs/tasks/PILOT-004.md` | 2644 | `sha256:5094604f78ceff16e92a34a30184d17c9be41404466af0e00dfe4e52ed7202e0` |
| `docs/tasks/PILOT-005.md` | 2519 | `sha256:624048b4c44a3500ec1fdaa9226584ac620886df2fbec5483064042eeeb29f0f` |
| `docs/tasks/PLAT-001.md` | 2708 | `sha256:2021eb3e0ca1b94fe71c60b8a56d43d89b25fa4c70f70a471d93498f8294373b` |
| `docs/tasks/PLAT-002.md` | 2640 | `sha256:e8c20b7cac4e93cb1e603bb204d4b6fc4df99a9ef9a8cb277fc7f95a35a0cec8` |
| `docs/tasks/PLAT-003.md` | 2682 | `sha256:1dc49b6d6e29b7d42e4996d0caf032d6d0ff5bafbd8b7ebfe9e79e354b9d4382` |
| `docs/tasks/POLICY-001.md` | 5101 | `sha256:6ed61a38f59df450268dbfa6b1fec08317b43775ec6fa0e7d2e1327dc6d2fd5b` |
| `docs/tasks/POLICY-002.md` | 4525 | `sha256:43aa936ad3c3505e8ff5c5e153bd95943a45400b8ac9606ac0b796c6ff66b5e5` |
| `docs/tasks/PROD-001.md` | 4237 | `sha256:0162d8eea53126f9279f0328975a5c32dc421da35519a5d96ba1c66409f06159` |
| `docs/tasks/PROD-002.md` | 4766 | `sha256:e84e044267d8294d2b72ad88e5f55bb8a717ea281ff8dc873397b615213d6a00` |
| `docs/tasks/PROD-003.md` | 4077 | `sha256:ea1ea359ac5e56b07095c11a0cd92bc1612d1e0a0c2340e40ec3cb3b9072777d` |
| `docs/tasks/PROD-004.md` | 4483 | `sha256:e31ec6b865942952e5c47de7a6f1b256f56fb3057f07e9628a52991fa3ca08a8` |
| `docs/tasks/PROV-001.md` | 5736 | `sha256:2de85a015e7e6f26a7a2e23fe37b33dfe8feb5776c53eef0d4b19184037a9ec2` |
| `docs/tasks/PROV-002.md` | 5905 | `sha256:d7b0528a70485f23644252e3e55e0af787b1d1a7a3abc63a0972ed789eb4520e` |
| `docs/tasks/PROV-003.md` | 5569 | `sha256:8609fdf4179a37364851032903e03e3fe3d0a964e0a7f72d9be9ab292e671c7c` |
| `docs/tasks/QA-001.md` | 4550 | `sha256:7a9c2045edb9fbdaae652b8a27cae293fbc2eb7320220787cba540aba7828be7` |
| `docs/tasks/QA-002.md` | 4980 | `sha256:5dc65b134f91a95cbd1459430588a977ff9ba6f507a4b40f1234a685094b8e1a` |
| `docs/tasks/QA-003.md` | 5343 | `sha256:8f126cb41f6f653be746d93af9b879228364a1a2ec503bc27949a100b95ae33e` |
| `docs/tasks/SCHED-001.md` | 4115 | `sha256:495f11a447f4e94c533c63948369dc652b6cc54f8fa6442856592f5965c6ca94` |
| `docs/tasks/SITE-001.md` | 6822 | `sha256:da5d3b0a96109247346761cfb1107edcb9c5ca3dafb77b3f41bf8bb945f3655d` |
| `docs/tasks/SITE-002.md` | 7967 | `sha256:fcacbc6fb21059da4eb81d16ab2f35f2922c823ade761a5c146e87b7766d71f3` |
| `docs/tasks/SITE-003.md` | 8476 | `sha256:ae5f22489b0b012ac090ef9b7cdce45f6e162da5ad1334f01279b576b575b942` |
| `docs/tasks/SITE-004.md` | 6776 | `sha256:a377e05c5144c6ddc970a491e3977d7d162b69b9717cc73100626a3aa4feb1dc` |
| `docs/tasks/SUP-001.md` | 3487 | `sha256:14274a8406ccf2da5b1ea44edc23ff6931c7ba43cd13d2f216968912c878a235` |
| `docs/tasks/SUP-002.md` | 3226 | `sha256:97f528aac3ddfcae553c7c5dbfa2922c0b7391829b995be863c75a0ce019780f` |
| `docs/tasks/TASK_CARD_TEMPLATE.md` | 1912 | `sha256:a48fa6d44c002d8ec15070180119ad5937cd501850ad5c2e5c8631dc371f4718` |
| `docs/tasks/TOPIC-001.md` | 3822 | `sha256:88f39d2f6e78645b3a10295d0567aa8b506849e56c194f8891a8dcfaefa91cdf` |
| `docs/tasks/TOPIC-002.md` | 5060 | `sha256:4d8b12cf86155fdfd472365f3b15791a301103c4ec3030ce261a00cade387b4f` |
| `docs/tasks/TOPIC-003.md` | 4816 | `sha256:e498634893c6c2656a01ec0de644d3848d13d0b008be27bbb8c1a46db5a0e107` |
| `docs/tasks/TOPIC-004.md` | 4711 | `sha256:80a2f023f7030ffb5ad5e860d5ddc0deff95c74f25656c8e6997520754e015f8` |
| `docs/tasks/TOPIC-005.md` | 4592 | `sha256:6c3e16e7b0ac2631598efebdf917e4844da985d9f9959efd7c007ea351227615` |
| `docs/tasks/TOPIC-006.md` | 4233 | `sha256:da8038740c9dfa068bfd7634e0cf4fc5259eed093e7ca0b46db1b6ffa6ea0e99` |
| `docs/tasks/TOPIC-007.md` | 5104 | `sha256:97f8cd19bc151d7ed4527bbd1d24d430b1df8853903da17a9f3ecb05b559f1f2` |
| `docs/tasks/TOPIC-008.md` | 5594 | `sha256:2cc14a318a249acaad11dc16d0338a274ac41f49c2a305f820a47d04e8450cf2` |
| `docs/tasks/WORKFLOW-CORE-001.md` | 4828 | `sha256:7e8986e3c993e1d333de9e3d584eb947929a2fdf117c2b46908882fc920b8502` |
| `docs/tasks/WORKFLOW-CORE-002.md` | 4975 | `sha256:a81fe9635ca8a6e18f73ddb7892bd60c34fb6bdc79232ee6a1ad815f47f31333` |
| `docs/tasks/WORKFLOW-CORE-003.md` | 4559 | `sha256:5151941eb2fe23b6585f097c3992692a9bee91f2943a8111b2e04c15d1c92a3b` |
| `docs/topic-evaluation.md` | 3731 | `sha256:6834a9c0450c51d1ff8ea5e9fb01b1367e42027ed61c5c30e1bc577d139b93f3` |
| `docs/topic-grounding.md` | 3988 | `sha256:2b17bb087d792df4cac6bacd3d35c3ccc89a7f1ceaefb6661f8897674b7abbb3` |
| `docs/workflows/README.md` | 217 | `sha256:b5669edc2191f6b372a613724dfca501f25f27895f95dc03b8a9e1abdb520432` |
| `docs/workspace-design.md` | 2749 | `sha256:eebc9999b830ec4f38b9d47e689c00cbe8011e42b10d1802b6d9817080f98082` |
| `docs/workspace-navigation.md` | 3066 | `sha256:61c5d9fd2f3b0b7ac1a76d70b0b775cea9f03067ec569d462520047e7674f079` |
| `docs/客服回复策略方案.md` | 5217 | `sha256:8d306860110bd55b953c6a0a9c730da3f44f836058c06a20583ece5bed575e0d` |
| `docs/平台发布接口调研与小红书迁移方案.md` | 10826 | `sha256:a65c2c50ec4d1bb66753fe6f87797061b8ecb0bd66803547f82e4a565570b937` |
| `docs/真实账号自动化运营操作手册.md` | 20023 | `sha256:c344c5a8989e667fe21a18dd078e865d824c52854d4dcd387d01d133a4e85b2f` |
| `docs/网页管理后台测试说明.md` | 11940 | `sha256:763a3da77d37625a5cb2e1d25ea070a56d24fae90d9a7b24bd5758f713fd228f` |
| `docs/运营规则与跨平台低风险操作.md` | 5661 | `sha256:edf138d37e245bdabe8df6d7242d0e3c25b113cb7e4f6e53bf48e1d8f07a47ff` |
| `docs/项目开发进度汇报.html` | 24382 | `sha256:a1343ecf06b7f43f629f391bb62b6c40657226cb9578b53e95cb4ba2ba6fa85c` |
| `infra/__init__.py` | 47 | `sha256:8517a486e9a61a8d1e10284f75abe76808de8d787a0422021f07ba28d935cc82` |
| `infra/compose/README.md` | 434 | `sha256:1e161168885e43eef8aa36e0db56f7c3efeb1017f724da61d6ff2dd4889f20e7` |
| `infra/compose/postgresql.dev.yaml` | 327 | `sha256:de8bbf10639bb4d2e0d84fc0c4bc5d3c00a35bc28c006fe1c9c1c218833342bf` |
| `infra/compose/storage.dev.yaml` | 329 | `sha256:808305cdc492d4071c44f8aef8c520a31e7d1f078192212bae988c50fab9a43c` |
| `infra/foundation/README.md` | 860 | `sha256:a23dcec3ad35f07653da5754e88991e22e94f32c0a2fc5f351b4cf5b7df373db` |
| `infra/foundation/__init__.py` | 6456 | `sha256:12e780eb299103172e040ed80db7ae326b4c4b1ce60a1352cb6314f9da1404c5` |
| `infra/foundation/agent_output.py` | 3850 | `sha256:1cccce9183d544b790a3c8fa42b3aa8ebdbbbcf4eae6e6a79acaa741b9640731` |
| `infra/foundation/control_plane.py` | 17853 | `sha256:0a8d1ddb9ce229f40ce9a439b7ff0571ac74ef65dd1856e15363736005d04662` |
| `infra/foundation/costs.py` | 5630 | `sha256:1d9ff1c44ebd112a80cbea4430b4803c3efaba1bb35393065cc4c99b1f9be831` |
| `infra/foundation/database.py` | 8396 | `sha256:b2d01f3dd95dc905d577a3bd9a8451a9d0986795ac97fae4973668ccfdac4776` |
| `infra/foundation/event_validation.py` | 5119 | `sha256:67aa53a6d13c029075971a5a8c3d3503f8cac9a5f37fe3ad15ed05a4e4b0b2a4` |
| `infra/foundation/local_json.py` | 303 | `sha256:72f3543ed8b7883c286b7b0d4f8b9df1634bb07df884e9be67f67e0143852f12` |
| `infra/foundation/local_storage.py` | 22281 | `sha256:3cb45b2bd1aa448b98712d56e764ad81d56a9eb74fe8d35f3d7781509062e97d` |
| `infra/foundation/metrics.py` | 18565 | `sha256:295247eb7663dc5cae1b1c63fbbc686e78ee01f3a956cfee1c99a61a84226881` |
| `infra/foundation/observability.py` | 23622 | `sha256:a3c1b6b4e3d30aa2e2659d0b61e62651b0b27f7cbc309938e42f52e97224d979` |
| `infra/foundation/observation_contract.py` | 3776 | `sha256:df53eccee5054c42482eb33472b6e68009db0b14df4f1aafb8f696ae33cddbc7` |
| `infra/foundation/outbox.py` | 26570 | `sha256:a6d67caeba09688a547d4545f09f92ea60d674201be7a062702ba5bc16e54ff6` |
| `infra/foundation/platform_contracts.py` | 3526 | `sha256:2c3ef579c799afe430c13c1a44bcdb77eba0ef3f6d5060b68a1280db769a8c99` |
| `infra/foundation/redis.py` | 10940 | `sha256:fc4b2ee4818332bc20d09d36c4e2082dc181a02ceaebe716ba006a0916128cdf` |
| `infra/foundation/s3_storage.py` | 13342 | `sha256:55f7e2a079a7e36df6e829d76921c97cd137cb2b651d382656a6964fbfb01f59` |
| `infra/foundation/storage.py` | 15613 | `sha256:d5312f8641d549d2a131d2354a2641cda416af3f171fc897f39cb5d324f05e06` |
| `infra/foundation/task_claim.py` | 19001 | `sha256:2a34f7857f435f3b621c4d94bdcb5dea4582da300d5b066284bd2272e394e233` |
| `infra/foundation/task_failure.py` | 29891 | `sha256:a589cb75bafda68ad0579c78d471a63aeb402f133dc6b45d2939f9c8a00b6853` |
| `infra/foundation/task_failure_facade.py` | 1556 | `sha256:8bae213dd0123c039b357b4e4e90c323e5e432a2453aa82e0d4fc8da809bcbd9` |
| `infra/foundation/task_queue.py` | 15164 | `sha256:df59de8100bc23ff72f6b7931ad29c0e7bf72e856ae488bbda0ebca1cd4b78e2` |
| `infra/foundation/task_replay.py` | 13707 | `sha256:15fc069430d8f28479053c79768c4e93502ca0f99814e6d6f4094d75ab0e67ec` |
| `infra/foundation/testkit.py` | 8356 | `sha256:e8c6ec04836e940bbbc552e8b50dcf46392b7a78f9d5b8ede885f2c068a6ab43` |
| `infra/foundation/tracing.py` | 8035 | `sha256:25be4e1eb3f2f525fd4f2ad511468a267f981174e2deb7a9295e996b7f1379b0` |
| `infra/policies/README.md` | 240 | `sha256:c7a0b5a63ec214200d578632ad4c1c3df57a035a4044b80606c73bcd044c1e53` |
| `infra/policies/data_processing.py` | 3736 | `sha256:3d2ccb3cfe0060fd059f621502d16673f2cb8af8d22966e0efcc8c48daf00a52` |
| `infra/policies/operational_targets.py` | 3416 | `sha256:443362dd11e2cc16a86b1d7813c3ec955e269adf97f992575e4145e2ee5c0e03` |
| `infra/policies/real_account_dependency.py` | 1724 | `sha256:bdbdfb89ae9935142e795b742396bce1a64b74637e2364ef1ab961b643c97999` |
| `infra/policies/vendor_inventory.py` | 1778 | `sha256:7a53a4fe5bc18d8c0e965bab0c1b439cdeede18bd3afa8086442e728b2b353da` |
| `infra/scripts/README.md` | 232 | `sha256:3133305471dea545dbf7503d1576841b6b72000737f4433e0f7682b253af8a40` |
| `integrations/__init__.py` | 65 | `sha256:ecd92f6702d3eb8d52976df2b51be0f95245a83269ac4a1a7be3910e8f43d866` |
| `integrations/langchain/__init__.py` | 971 | `sha256:41830854d6cd7c2018d664e7b7d0c12196c7c274c0fe8b0891f54ce0e702a170` |
| `integrations/langchain/compatibility.py` | 1520 | `sha256:32b9cd3239235340258f18c66d5b9618aebf887744e1b22566eb8045a6e101df` |
| `integrations/langchain/model.py` | 5182 | `sha256:02d61a9284d1c8c797075dd4f48555bd4e81fde8bbcc580bbfa826e8c5aff9a8` |
| `integrations/langchain/parser.py` | 1949 | `sha256:24dff22112d59e8a48fed5e271946fe4ee528b7d27f3cf9280edf2d1d749fbc4` |
| `integrations/langchain/prompt.py` | 2707 | `sha256:6d8e6202e5029e2376cef66dfd3fe646e223f923f14d41a28677117984dd37e1` |
| `integrations/langchain/responses.py` | 5442 | `sha256:fe7295f780fec55e6f9035f4f1d15ae8f3db412faba5613db0d4c91d17d0285f` |
| `integrations/langchain/retriever.py` | 1617 | `sha256:a47c534a056327241b70227a7e48738dd53dfcb110b1ca66239228de6f2cbe87` |
| `integrations/langchain/tool.py` | 2666 | `sha256:a7b1bfdddcc4c9522cdfb2702791daee7f582b1c190448cd4afd16bbd1a80a80` |
| `modules/agent/__init__.py` | 1280 | `sha256:a06553787bfab3911f9af5695e957bbd513e8350412534c927b03b940298c7fc` |
| `modules/agent/ledger.py` | 4340 | `sha256:a452b79ca2211224570f4055890727b065d1ed754cb3da95210f6b11ac611218` |
| `modules/agent/planner.py` | 8978 | `sha256:3383890f236ad866ab485e6b4b53c96ec4d71dc93b9b0c90b29d1720e915f946` |
| `modules/agent/qa.py` | 16635 | `sha256:9e840c8e2085059c1c8ea0d16330f5342f3c0cee9cb79788468bcfa212efbe3f` |
| `modules/agent/registry.py` | 8416 | `sha256:87e78b183ee95983e8c125d7b449384f961b9039bc0fac4183129c0629c6c8db` |
| `modules/agent/research.py` | 14446 | `sha256:cdb0fc341bbd73722547f5b73962bc73dfed4cbfe03e17940b8d839398dc15f5` |
| `modules/agent/rights_provenance.py` | 19211 | `sha256:1540aa55bb83284f3ee0a1f880afb5fa8776f372021237f083ee7456152f3709` |
| `modules/agent/runner.py` | 15089 | `sha256:b6e1954ef732fea05a4a11a047ca62e8a15393f1ee7a22b6cd88a65cc5a0102c` |
| `modules/agent/tools.py` | 5858 | `sha256:7940a6a742b914d1edc9731f62af6f3ed86907712335063622d1404c4f7328c7` |
| `modules/agent/transform.py` | 21997 | `sha256:433b3cba99d57549e0562429a5fbf64e30761e92d74aa9ad6e6275b28aa49570` |
| `modules/analytics/README.md` | 2383 | `sha256:6477ad36c8cd1100aeef841e0ba6a5cfc26862c212993aed40ab37df662170a5` |
| `modules/analytics/__init__.py` | 2104 | `sha256:1e10a8a5bb62a97018f96ca2c1c98db8280e117a1daf77befee6fb7238bee57b` |
| `modules/analytics/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/analytics/catalog.py` | 37142 | `sha256:9c908192a044b7f9446d5cd862b50eda12f5cb41ee1dbea3e1bf982c6e6c6e19` |
| `modules/analytics/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/analytics/geo_quality.py` | 17234 | `sha256:d6b50a7bb8a2d61326f852dbc1a2f14f2077511f7da6d0c954889b15821a03b8` |
| `modules/analytics/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/analytics/kpi.py` | 25417 | `sha256:6eb7de07752055fb69fe9a34235acfe0b7f8e15f8c82bf11416d0db07649c205` |
| `modules/analytics/observation.py` | 30715 | `sha256:38bf1c41cb6dbaa55403016b80b244ead2347e28ce79de3a5bdac86d0aabe2d6` |
| `modules/analytics/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/analytics/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/analytics/service.py` | 114 | `sha256:69adb2276cb72e7644c0b2cbb45edd06df428414efa45a7b2cfb47dc9f5580e0` |
| `modules/approval/__init__.py` | 164 | `sha256:d1592badd9d7516e13d290ea646d4a8acc2f195767d808cb8a9e6f9e16a9f4a4` |
| `modules/approval/service.py` | 22996 | `sha256:e0afd07b7567e983b85189e8cf37b35ff94b6e30203f96b86749ca7afb3dc669` |
| `modules/audit/README.md` | 988 | `sha256:5164a06bf25887c90400660854b7163bc65f0dd6dc1b41b37afb23e1dc799161` |
| `modules/audit/__init__.py` | 914 | `sha256:a97b9e009fb27ba0a23c4f91a46e0de76b708b0d0a8177bbf6418323d506c34a` |
| `modules/audit/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/audit/deletion.py` | 21857 | `sha256:ca4c91f85174962362b1f62e1607608e32683a26c4fc65efb6669b78d25f616c` |
| `modules/audit/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/audit/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/audit/infrastructure/audit_schema.py` | 1004 | `sha256:1b5e88fd72649fbb47b8c5582b0f5b250162ddb4139d597a5215d2554775945c` |
| `modules/audit/infrastructure/deletion_schema.py` | 950 | `sha256:3ea9b517a8c86875375e591a027d3031432e4afe277fa27a0be243014652961d` |
| `modules/audit/infrastructure/local_recovery.py` | 8254 | `sha256:5dfbd1435c6a8236952190bda1065d8ed4427085a36edd584dd510d3e6fdb522` |
| `modules/audit/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/audit/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/audit/recovery.py` | 14142 | `sha256:c6cf47b46b12eca2a475f54d2d0e077ae954ff872a969139b43e157e9f3c58fa` |
| `modules/audit/service.py` | 17918 | `sha256:0e55943c627c86bc9cefd3c30970c6c7873c2aa68fbcd4c496c15c0383018e9d` |
| `modules/canonical_content/README.md` | 981 | `sha256:2e946a46964c5748dda89f7807c7c47c82f8ad00149ccb2270131052c479a825` |
| `modules/canonical_content/__init__.py` | 343 | `sha256:f2f6ac5de0f15274c60ef341de577df5317809f74c4ec613b002f5a50a5302a3` |
| `modules/canonical_content/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/canonical_content/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/canonical_content/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/canonical_content/infrastructure/canonical_schema.py` | 11237 | `sha256:13c979cc852eec0712fc20de2a3f5cad2e335d967b700bf042eaaffd7684eb4a` |
| `modules/canonical_content/lineage.py` | 11348 | `sha256:5582813759b6b141266216df7d4787f60a523c7df9dcafc6e5ec6ad70d6058b6` |
| `modules/canonical_content/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/canonical_content/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/canonical_content/service.py` | 72339 | `sha256:b31d91dddf767e258406221f6a8144d9a43fcb86811d8cde9a5d965984bf3b33` |
| `modules/content_studio/__init__.py` | 1212 | `sha256:ad9d3b53e6abe43954df12d764cff87ac0b77971bdefa6618ee7e89113dc505c` |
| `modules/content_studio/audio.py` | 3458 | `sha256:dfffafa90f7e40db15fda1106db53786a73d2c0e582579c73ea5786906901a8f` |
| `modules/content_studio/collaboration.py` | 10820 | `sha256:b33c08e12ca7bb4350ab6656f98680fef2d40c516729ef6540b1d3bc61d8c3ec` |
| `modules/content_studio/column_performance.py` | 4502 | `sha256:ec3b8ecaab24cac61a0a91de764687a2ad40381f495a05863de4b0f613dd4e5e` |
| `modules/content_studio/contributions.py` | 13441 | `sha256:b7e07ba14442ac4768e20acb0804952c26fa61d49bb1a6930fc4800415e097ba` |
| `modules/content_studio/costs.py` | 7861 | `sha256:580d34d109adecdc79d59a27f546b75d2de429359686fc77f0fedaecdfd0d32a` |
| `modules/content_studio/creative.py` | 15456 | `sha256:5de3a855ec25d5f18aec727e3cf16d5f2b8de69828bdb999fe40af4b9db5a960` |
| `modules/content_studio/discovery.py` | 1559 | `sha256:c5ec48430f6bea4a104df7a499efacab5bd4c10426b0c4ab2ad80e45a8fd82fe` |
| `modules/content_studio/douyin_performance_export.py` | 5041 | `sha256:0fcf05c1e7c73d546da7262dd9fc43c84cc26694d2c596c06093fe98b7899306` |
| `modules/content_studio/draft_revisions.py` | 14061 | `sha256:c62c549206a114ccb381857d6a3d9b09c3ad86ed55f959ec38c1d34808ab2193` |
| `modules/content_studio/editorial.py` | 6512 | `sha256:753e7850990375fb38643159a7ca972f9839cf3a3a64ad97f6e1c0eb9cb23e2f` |
| `modules/content_studio/experiments.py` | 29260 | `sha256:12796804d85f98afd94adb356fe3412ecb8546359f578db59a4414f2849eb382` |
| `modules/content_studio/impact_tracking.py` | 40757 | `sha256:07fb17cb0726c3446403d0ae6d31428886a9ec91609b80e3c2a6e9ea266183e2` |
| `modules/content_studio/jobs.py` | 8950 | `sha256:4fc40546b8b818bcabac7a6cf4648b934f1f47d00ca68f5dbc15585ad77b1e3c` |
| `modules/content_studio/motion.py` | 7893 | `sha256:bcb5d2a6c4d133a83b0755d3903e4eca962e5959341832ef32d5544c45c59134` |
| `modules/content_studio/owned_site.py` | 10587 | `sha256:4a85de07adf73fa785202170e093125aba363eb77c16292efc910f3c4ba188cf` |
| `modules/content_studio/performance.py` | 18718 | `sha256:344e1105de5f152ca62531e600cbb4ca8da203644eb19f2f50ce82df83fb52da` |
| `modules/content_studio/publishing_experiments.py` | 16730 | `sha256:8a1b7dec924ac93496ef54974d8cbdb5d2294e208df5a9076e4f91410bfaa7e2` |
| `modules/content_studio/recording.py` | 7563 | `sha256:76386195e75f4394b09186bcc2c4d0b7603d70c192083b0d31671377dcdc934a` |
| `modules/content_studio/series.py` | 29390 | `sha256:830aad1ec67b2018642eff2d7b8f198c330e81d0270659ce7fdb88f03aca1f23` |
| `modules/content_studio/service.py` | 35942 | `sha256:948e31f4afd2d66ba20c20ce97715bf13064c3e395db2fa78e442141b5b6f9e2` |
| `modules/content_studio/shot_library.py` | 5176 | `sha256:9be35f623502971ff2ae1a315bd9751ba85aa9c588015217e4bf88d6bab55d75` |
| `modules/content_studio/source_collection.py` | 51226 | `sha256:5c29b0e64b1d34bb0a5a09dd2abb999c0d82cd05c8f64996535d6f24c16fee65` |
| `modules/content_studio/source_collections_v2.sql` | 7946 | `sha256:79735db2c598ef47b8f3dab3df85be5ddf45e1bf107275e3928dc1ad9397946a` |
| `modules/content_studio/source_import.py` | 8459 | `sha256:84fe1f01ffe79ebd68ebeff34b0815c206b652ca66e1dd1750d587de0924b364` |
| `modules/content_studio/source_library.py` | 23692 | `sha256:31e3a5f38fa1153bb935bc6f8a5d34dd70db20652b08bac774f2bc84f4f8e1ff` |
| `modules/content_studio/source_materials_v1.sql` | 675 | `sha256:f8dfb11e1e90e879e0da58054a3902b5d80b6fe8362ab0086abf47baa596d44f` |
| `modules/content_studio/source_ports.py` | 924 | `sha256:12a6e6a689f155c71889f33e355d19d8b94b1ff1b84eff362259c4b4641c3153` |
| `modules/content_studio/source_topic_pool_v3.sql` | 5277 | `sha256:fc87978d9a645f9d8680387db14508c929036eb1ab0c5108addb7c0e9cea6b1b` |
| `modules/content_studio/video.py` | 13401 | `sha256:ed5cca2c25c28e22abf7d6485a5d45fa938884123384fc81a183560f225c22d3` |
| `modules/content_studio/video_qa.py` | 15271 | `sha256:2bc6b33c007899c2737e19a79c7ae2d77d12a88bbdc6d94e8444e0c088eaf606` |
| `modules/distribution/README.md` | 994 | `sha256:787483e08928d109818b917c5d929aa3ef8859bb8bead15dcf6e1927ac05c28e` |
| `modules/distribution/__init__.py` | 2357 | `sha256:fe221caa6043bec6b75e2c878fa3e6ad9cf7544bbe39c6118418d9f5def9f450` |
| `modules/distribution/account/__init__.py` | 424 | `sha256:749f177fd52b3ce1d5ffd03a432f9163f157872bb777ed7d4b538d17a13e48e7` |
| `modules/distribution/account/service.py` | 35110 | `sha256:d1e6db06a6d072779e7c71b6b34bcedd4a3e8e6eabb945404f701fe0c9c2501e` |
| `modules/distribution/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/distribution/deadletter.py` | 26876 | `sha256:743a1cf43fa0de5722c18591f5120d72fad5aee8e3c78da4a284c3360206429c` |
| `modules/distribution/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/distribution/fake.py` | 18690 | `sha256:2d84958aa65bfe00c44b8e7b8625f6a56ca9fe32f1fec83925359d3bf2175773` |
| `modules/distribution/fake_workflow.py` | 10274 | `sha256:b486f9bacce551d9a3b8f76112c1bec1f75c4751c6e63d0de91d3d43706e1fca` |
| `modules/distribution/idempotency.py` | 7385 | `sha256:b3128463138fc54fd3c11327c1acc382770f3c86c07ce6f8e87089b5e841ee48` |
| `modules/distribution/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/distribution/killswitch.py` | 11519 | `sha256:601916ef49a63726739862d0e75601e4f082f03a9d1c606851f6d200486053ef` |
| `modules/distribution/manual.py` | 12030 | `sha256:f0ee346caaf5ca17d801c72ae4637b56e73c7ecb46866eac26c3bedc41366420` |
| `modules/distribution/matrix.py` | 7026 | `sha256:a5f92bb8a6fdb0a9a4144265b1e6f5240606e316c8968925a8da7059a83a5bb2` |
| `modules/distribution/oauth/__init__.py` | 691 | `sha256:c4ed3eb98e9718b592fe476fd8ba12487d9fa23141c2f8e25444a07915fe0913` |
| `modules/distribution/oauth/service.py` | 31761 | `sha256:3c6b8a46c22862318efa1cadd4294f3d30133d1689fb6a2a93c5e8a2cd1b6870` |
| `modules/distribution/package_storage.py` | 17473 | `sha256:ff459bbe1df36375c3c217b37c7d8e69c4a26e1d0df70a8d6fabb1a0664a500c` |
| `modules/distribution/ports.py` | 8006 | `sha256:7ec689102e54847a40f2542eea7f9bdbba4e5b7f993852a6d4a72202fa28abcd` |
| `modules/distribution/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/distribution/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/distribution/reconcile.py` | 7871 | `sha256:c63adf278ff3598470eb1d52f1e44d86936ffb6fe4c19efedb851e6832f4cd49` |
| `modules/distribution/retry.py` | 8489 | `sha256:c4914947396dd2e7da403684c13bf0441a37fd96ece886d2920d2b5ab0d8d2ee` |
| `modules/distribution/service.py` | 41880 | `sha256:be5dddf6e274d4966b50c3bdbc9457ead66a11de421bbfd7d4907edeebeeb47f` |
| `modules/distribution/vertical.py` | 7395 | `sha256:25a36dad477cac04ed8910c790be7079ae18fc0b3162c2f670cbdcd1e46f7110` |
| `modules/distribution/webhook.py` | 15439 | `sha256:70167785c98e14a6666761957891e5396948254589bde5ab2eed2f04a68739bd` |
| `modules/feedback/README.md` | 1416 | `sha256:76e1e4d95675eb9abb66226a40baf6183b93c7b9b08015d7e14e8ae1d2c2da89` |
| `modules/feedback/__init__.py` | 292 | `sha256:6de03fa123fb13718b44fd313b3a80a71047eac16082f873607ecde5de85a540` |
| `modules/feedback/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/feedback/core/__init__.py` | 1327 | `sha256:c206543ca9a5e897477dca909efb53c5c6c894be973725091610754ebbbe4069` |
| `modules/feedback/core/contracts.py` | 11041 | `sha256:31d35058ccbe666b12c24909606c28c0bc665ad5d576225fe78b004e79672c8e` |
| `modules/feedback/core/feedback_action.py` | 11139 | `sha256:9511091c96d1feb92260304904fcaaf0e00922ec006f20522338caac130d63f5` |
| `modules/feedback/core/feedback_item.py` | 14518 | `sha256:20974a4d8dc25a4163a75c44e710f72651d7971a6ec7cfc45e403f9f287c4f9d` |
| `modules/feedback/core/feedback_recommendation.py` | 6856 | `sha256:451899d1414724e048fb358f1cc4343139506197cdfe7faee4331b007ae14364` |
| `modules/feedback/core/service.py` | 13825 | `sha256:31b22885735431668d37084b76d931076dfbb6452b697dae783fdcf79b64e3cc` |
| `modules/feedback/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/feedback/exp/__init__.py` | 164 | `sha256:2051a3f44d482f76144923ac4b173223a14a086a3ede31d878feb1a23444e654` |
| `modules/feedback/exp/service.py` | 12558 | `sha256:21981d9a11a563d8e21b73ef601390855a36b6e7ab71ba0301d20ab31748103f` |
| `modules/feedback/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/feedback/live/__init__.py` | 164 | `sha256:749c27e9b20f22bf918ff60ae74c9e2c622345098d026966b6569b1ae8b26dea` |
| `modules/feedback/live/ports.py` | 297 | `sha256:aa52371e465eb089b27d57191adee6bc0b77b5c69587fb16a4ad3d928474b968` |
| `modules/feedback/live/service.py` | 14381 | `sha256:b7e02dd0ccd309ab6fdd6e53ba6bf68d3862ddaa858c90daffe93d132ddb5c4a` |
| `modules/feedback/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/feedback/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/README.md` | 5828 | `sha256:22aa8c7bb68bdb36241756493ced135449b3d44a75775a1e575366e28d51bf2a` |
| `modules/geo_content/__init__.py` | 1769 | `sha256:63a3e97f0b5ba414554cae53610777f0aa3832b17ffc871f5226425ffd5b4854` |
| `modules/geo_content/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/fixtures.py` | 44202 | `sha256:bbb1f6149090a4e4b2cb5618c27048b157bf9af1797b2de9f8ec9093dd45ed1d` |
| `modules/geo_content/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_content/runs.py` | 36757 | `sha256:db4c84f7be6c3de42daab3e5643eb75c90aaeca66a61276903314237ec03bf2c` |
| `modules/geo_content/sampling.py` | 27580 | `sha256:40aef2cbf4115d1db79c2afe3666f2b625b40124be71a7cb6fded3eb1f6c1379` |
| `modules/geo_content/service.py` | 72164 | `sha256:0525f1fcbb65f006dda222051818cafbf6b71118d08e353583a05c2722133bf8` |
| `modules/geo_region/README.md` | 3022 | `sha256:330ef86711e8694c776b6c129432558dc9d99a52cfdf425eeb02a350e68dadd5` |
| `modules/geo_region/__init__.py` | 910 | `sha256:9e079d54bfc3d784f78d15eef051e2007c30a725e9c24a668550f982302c8296` |
| `modules/geo_region/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_region/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_region/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_region/policy.py` | 59186 | `sha256:5344aa977b3cc5407da775f6b50077946fe4dbfe1c3e11628d0b3531081bbc6d` |
| `modules/geo_region/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_region/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/geo_region/service.py` | 67275 | `sha256:252d8889509bae6bd56960ec453115ee06ca434e259c9b3128ac9dacae2b87e9` |
| `modules/governance/README.md` | 990 | `sha256:103212d402527320243e32ac360510b4b50e1ef5c5dccb006c23a727bcd20b65` |
| `modules/governance/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/governance/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/governance/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/governance/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/governance/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/iam/README.md` | 993 | `sha256:f12e99e2d64f12c08c540ef18ef02b8ceb041548dd2387e079ea79f757b13aab` |
| `modules/iam/__init__.py` | 180 | `sha256:b7eb59b5fd7f1436f985008b4e177a12a2029c04105ca33406af33098d314052` |
| `modules/iam/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/iam/application/__init__.py` | 119 | `sha256:9369e8576108c0a516fbc66a99e8ee4e6477b015aae6e7f4dfafeebe16990031` |
| `modules/iam/application/service.py` | 12910 | `sha256:2f877eff767df8784634841f93e69602ad570943851008e600cccf7611a4e8cd` |
| `modules/iam/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/iam/domain/__init__.py` | 189 | `sha256:b4f0d22d75f7f293903262881bc4e3cf9b29b8bbdfbd57c7898c94cfe59d8095` |
| `modules/iam/domain/console_permissions.py` | 12794 | `sha256:9fb4effb11d0ff9a8461dbbafe799c07833f5e65b79a9a065a51b79a15362104` |
| `modules/iam/domain/models.py` | 3026 | `sha256:5aef5e983f804f9960a9bd66e43ffb46d070706fb24a79ce6b8ba17aac260912` |
| `modules/iam/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/iam/infrastructure/__init__.py` | 67 | `sha256:1a48e128c20b69dc100f239158bb71490cba12a56cca9c1e787cb31f88c3a30d` |
| `modules/iam/infrastructure/console_auth.py` | 11529 | `sha256:06287773dc095e1ae551c8c76830aadb5d2e72e0d7ebf9165286e350accee95d` |
| `modules/iam/infrastructure/console_auth_v1.sql` | 1072 | `sha256:9d09e98bc0bf3b85c7ca6ba2dcc413face144a7b246a4f9c24ecb7e738c3e72b` |
| `modules/iam/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/iam/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/README.md` | 977 | `sha256:052dce04a45312993b011df4680dcf571c19ab7a31a34f9dd3ded5c3bf657afc` |
| `modules/knowledge/__init__.py` | 389 | `sha256:dd29356333714384a2143a34c658cf64f6a79a79e792ab051c8926becc580bf2` |
| `modules/knowledge/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/core_service.py` | 36977 | `sha256:f9d064f846d03f341f93dd4b372d686683d48f3936c82a6f98c22370392f8179` |
| `modules/knowledge/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/infrastructure/knowledge_schema.py` | 14473 | `sha256:a5e1913ca5b1746f98a1bae8f8d5c45725aee05ac6c9e7d58d61addec215efae` |
| `modules/knowledge/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/knowledge/service.py` | 56746 | `sha256:e881c91f02ed344de27e4cf42eaca16b92f741a68868e008f4013081b99d8710` |
| `modules/media/README.md` | 6942 | `sha256:394381f5124f9e5279fc041edb466052e984b7ac0763689f647bbcafc4d85d34` |
| `modules/media/__init__.py` | 5809 | `sha256:0e08954dcdcf150dfb4077482912ad59f7e7295114d20e55c0473f9f973d1802` |
| `modules/media/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/media/catalog.py` | 33119 | `sha256:25327d0cef8c90e3b290cf916ca8a00180df85c90773e933f229029c2aa8cccb` |
| `modules/media/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/media/download_ticket.py` | 1411 | `sha256:90b4d367cb5dd1ac9c1fb86677f949faa78ceccbacad9ad9be87a0612d53c53a` |
| `modules/media/image_manifest.py` | 8231 | `sha256:7a60ef894b312aef04becc93a934f6850ba4efc424c79656f4199eb94431f712` |
| `modules/media/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/media/local_demo_generator.py` | 3186 | `sha256:17eb781f36cdadd86208695aa4b7748d843e14b1b54b175b7dff70f78370c206` |
| `modules/media/media_asset_lineage_service.py` | 24465 | `sha256:79a16fa7e2b28cc9b47282249b519b49d5ab2cd4ae3009497d8c11b79025b77d` |
| `modules/media/media_content_qa_service.py` | 28524 | `sha256:3ddaa2a53acd45d66b44e91ada1ad78be7cf708875c3147e21be1ff3e4663840` |
| `modules/media/media_qa_service.py` | 49251 | `sha256:3faece39e75e66b33f37061c4f1ecf00536e1034f45eb5fa5907e44c3e9245c3` |
| `modules/media/output_spec_service.py` | 43064 | `sha256:7a1657bdae6ea5402644eb5d9ce9e8239d8e117da972094d3c0fbf5940b50ca8` |
| `modules/media/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/media/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/media/render_retry_service.py` | 48032 | `sha256:af20524d9995f189db54be7ebc39452bb177b0f0e94cd4d432b232223916e309` |
| `modules/media/render_service.py` | 48904 | `sha256:dd5c9ef07b8f42e93f765c19d3e69f536f5842cac05a5cdcc1745d07f6a903a1` |
| `modules/media/script_service.py` | 48377 | `sha256:68d5c58fd7105c2ea2c7b0e26e1381c2ae045bb859ec0cda9c7cf2c4e9d74080` |
| `modules/media/storyboard_service.py` | 42047 | `sha256:41daeabfa8b43a35d271beb3e7143ad9b43c31bbe0f128a0578a591d3d37a896` |
| `modules/media/subtitle_service.py` | 43647 | `sha256:7c71068b9acf60b23afc1c09b14606d9f2028d3f6fd5619b92f1e0c165ed19c2` |
| `modules/media/visual_asset_service.py` | 42599 | `sha256:12d44fdfdcb060c39df651d529c1bc67e309e90204017612ba58d4aa1005374f` |
| `modules/media/workspace_references.py` | 20105 | `sha256:721e84a4c9d4be90d4708ea50f7901c968198b742d5bb60b3c707a65dcd993e2` |
| `modules/model_gateway/README.md` | 1005 | `sha256:a332ca6efe654cf4e622685c77b38a28ee562f8a1be7d6ba2509b12562e1db44` |
| `modules/model_gateway/__init__.py` | 871 | `sha256:5c29e98be94768044d5d592bb9524704d43cab3fa65a0b7970af190a6c4c4480` |
| `modules/model_gateway/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/model_gateway/approved_provider.py` | 8066 | `sha256:ce1256f2e219330bec0d65e0a8aa97049a8329047c39c8b4a6fea933b562635f` |
| `modules/model_gateway/budget.py` | 20144 | `sha256:e51616249c8f4cb563963158cdece5b75cbd8d4c232464ae31ab64a2c2838ec7` |
| `modules/model_gateway/console_provider.py` | 2757 | `sha256:214ea692b32ff9d3e7aee500b9abb76737c82c025b0d7bc428ba77639df52385` |
| `modules/model_gateway/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/model_gateway/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/model_gateway/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/model_gateway/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/model_gateway/service.py` | 17409 | `sha256:7f242d7c949105e0184e9603ce1c2c291b67428feaf320cbec4f2ecae09f5a3b` |
| `modules/operations/__init__.py` | 373 | `sha256:2621db7ff9a10444d1ac3d3d62ff383af2207721b7b6e9f8867dcded46a5beb8` |
| `modules/operations/account_health.py` | 5620 | `sha256:6798f98c6cea067783d63a3b25c5f6e2886f34512a0ae02e5fb939f1c2928ed2` |
| `modules/operations/approvals.py` | 797 | `sha256:0c765cd759ca4e3e9af6e0adc14d0d2ff2b7d4627543c4a7c2677ac9e1c89ae6` |
| `modules/operations/browser_recovery.py` | 2985 | `sha256:0b674afcf06bd1cc988c3262409444a8934d8828aa55f008f6204728d99ec775` |
| `modules/operations/browser_scheduler.py` | 12995 | `sha256:da9b282c4d105010f50b2465795d433dd9183bd331cb93e8aaf59acdebd94a7a` |
| `modules/operations/business_backup.py` | 7213 | `sha256:b81815c9f58e057b4dcfcac37814367aff68258a993dcc5f67345bf4cfd5b527` |
| `modules/operations/capabilities.py` | 7759 | `sha256:19c5ab00e227f80bb664bfd8e98dfe7dd178050e14e3c571cbdfd7f2629e8b18` |
| `modules/operations/content_queue.py` | 10944 | `sha256:6f2d79eff80b315af03637a3c30fff6e87f60cc5898422b8a8de32bf2af305dc` |
| `modules/operations/expansion.py` | 14366 | `sha256:5405e479daf11e7763bef93bd531c4b58119948a027a8748e0076dc720603a2e` |
| `modules/operations/offline_backup.py` | 14361 | `sha256:3e0cf4efb1d4e04aa71525111505331fd8361931cbb41837c2893df1d52c507b` |
| `modules/operations/pilot.py` | 20155 | `sha256:15399dbeeaafb97bdd4aa115a45b2412088fbf168d225cdff5e5227211038bd5` |
| `modules/operations/policy.py` | 32732 | `sha256:ade75c7b9257d3fb58d3a498a91ff5b366a42446afba2a758c2245840fa078fa` |
| `modules/operations/runtime.py` | 3872 | `sha256:2a47c05b7ff8b3c31960517a21c3a799d61e6d2a8b2f759327eda8e7b0444e6c` |
| `modules/platforms/__init__.py` | 939 | `sha256:83fe352288937597bbaee5c71952bb1a291408d90e3c7b04ac4c16afa412ad94` |
| `modules/platforms/delivery.py` | 50090 | `sha256:29fa6f42c971a79488127a438a80123ba9595706169ba9a6b0ccffb032752190` |
| `modules/platforms/receipts.py` | 5044 | `sha256:ad22deb78275eb4242dfba1aa34f8d1c0b482c09ccbf58701af0a6a7131f1ad8` |
| `modules/platforms/reconciliation.py` | 2639 | `sha256:e353aa4f032c0ee788d0f2debf6dbf97464e5d503b64fd42390cde865ac98ba3` |
| `modules/platforms/routing.py` | 10242 | `sha256:809e5ab47b383ddc8cc821d7ce247f0af359427fcb7d54e355bb4757b3ec7e7d` |
| `modules/policy/README.md` | 975 | `sha256:954bd9759bdc72358078bfaada95d1abc3ca7de4e4844eb865808379e01ee55a` |
| `modules/policy/__init__.py` | 132 | `sha256:28504aaa39143f70752288a9ffc05d41c9638c5953f7d09e48672619317da930` |
| `modules/policy/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/policy/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/policy/expiry.py` | 7523 | `sha256:eccd3809dd11d810e48cb5bb1df5a9fd2b958363ac7278c46e21d4297bd31c11` |
| `modules/policy/gate.py` | 15943 | `sha256:aaa1c4447c50d145d7c6249e8524a0061801a7c526702237ec8a650aa5748f3a` |
| `modules/policy/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/policy/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/policy/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/README.md` | 987 | `sha256:e48a2227bbd3f1ce7cdab28aada05559cabe626f2cd525cfa1e0e51f57b41712` |
| `modules/production/__init__.py` | 513 | `sha256:61d46dcd05748aeadaefcd3c661d052630d37df07d28f4232c7a740f3145618e` |
| `modules/production/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/infrastructure/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `modules/production/infrastructure/variant_schema.py` | 3526 | `sha256:76dfded0209f974e6ddf0c04b382d47eba1e25747b8219eeaeb090a275e204ca` |
| `modules/production/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/production/region_rules.py` | 14096 | `sha256:4ccd22d4e5d25652ef9db3125508bc63ecef6daca423b32aacd63fc31b8309b5` |
| `modules/production/service.py` | 10710 | `sha256:5f1a2e28ba76256f833da8cd5c3227d947059d63ff5bde98faf84c9ea93b7aca` |
| `modules/production/terminology.py` | 17562 | `sha256:1154b6d87d9bba8875a5e92f3d508c77efc5e22cb15a0525b0b0743490b392cd` |
| `modules/production/variant_store.py` | 16845 | `sha256:33c5f94ecb38d3f78ddfea18c8e6bf36f44c167395bd2fe33cf8c638c1b5b928` |
| `modules/provenance/README.md` | 985 | `sha256:bc25550431fbebf44d1901ac35485c932c2d8c770b045a629c7d17f2269add7e` |
| `modules/provenance/__init__.py` | 474 | `sha256:716749a82abae9d0578728126bcb9e6b3579ad4ac8d64297d23fe6e5b8c5143a` |
| `modules/provenance/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/provenance/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/provenance/guard.py` | 27531 | `sha256:667ddcb1e9165ac0168568351d94310412e2bf975fca3a74408ac99ad3e6bf00` |
| `modules/provenance/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/provenance/infrastructure/rights_guard_schema.py` | 3844 | `sha256:85477b41b0a394632fbc47585a47f2c9835f4fb0bfc98a0f17e9af63f0129922` |
| `modules/provenance/infrastructure/rights_schema.py` | 6316 | `sha256:0a5bd066fcf7a2926d8d634dc812913099d55dfd6cff58fff50b50bb49583313` |
| `modules/provenance/infrastructure/source_schema.py` | 3689 | `sha256:17b39d350bdcdd5bdf0e841a0927101bc20de7f2630c7d5023af7bbf3364f890` |
| `modules/provenance/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/provenance/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/provenance/rights.py` | 34740 | `sha256:d84ef16311ed01ee73ece73f31465a209d991ce886bd1e5db8c6adeb6031982d` |
| `modules/provenance/source.py` | 32088 | `sha256:1ed5c804909c53d369b13d8fdd7d5f285c4e086c2eae779852d2acf271c0db0e` |
| `modules/qa/README.md` | 986 | `sha256:13ad3920eef42c5a5c8382028f59d2f59018f584068a0945a9cfe6efe03fc17a` |
| `modules/qa/__init__.py` | 762 | `sha256:a1d21916111db5cfaefb348217863f773e63891b1328cd442bc9ea949c899137` |
| `modules/qa/advanced.py` | 16893 | `sha256:0bb41186256aaef73c736fea9984430ed2601530f78d2e2bd60baa2411bd587c` |
| `modules/qa/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/qa/container_runner.py` | 11741 | `sha256:fa208df88e8e63e1b01bd74b3030fa575b548b4a2557d92032d5d15aca8a4378` |
| `modules/qa/cross_locale.py` | 12471 | `sha256:6bf7e141511c2aa3a977a2e95d981c984fc20d92034d6cafc99eae336410ba26` |
| `modules/qa/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/qa/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/qa/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/qa/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/qa/sandbox.py` | 15590 | `sha256:6c09e84bf9dd3683f2fe64f1901967d3706c62b03da2a80042230706f5f6a950` |
| `modules/qa/service.py` | 19049 | `sha256:ff3e9c17c3a72dff3cbbcdd80917986fe0cd32f6c92719bfcef43387131c61e9` |
| `modules/support/README.md` | 976 | `sha256:6c1c721d0d7d03658e5b5b85b5621ed22073eea1b51bfb394fe7fecf1228f4fb` |
| `modules/support/__init__.py` | 178 | `sha256:de732bddabb7325d292b7371f827ebc6acc09aff4d23d61acddf2a0d48569fda` |
| `modules/support/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/support/automatic_reply_store.py` | 9428 | `sha256:3db711844b092e98697e7ac1233324e34dfc9e8cf297af1ac1a3b7c0e70c1058` |
| `modules/support/browser_reply_guard.py` | 4503 | `sha256:c8b1ce5647f42cdd6409bde2d88da81394595075ea5f496fec0d0173f7c2cd21` |
| `modules/support/browser_reply_store.py` | 7127 | `sha256:525968b66fabf0a2239f267fdad1f9c664907ba12f39fd50654f559c7337a224` |
| `modules/support/context.py` | 10408 | `sha256:45dd6133dfb463c48d2dada9973cc0b25d274887ae72cefa5e6dbb5ab280e41d` |
| `modules/support/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/support/handoff.py` | 14068 | `sha256:d52464ee305a11af15dec1bec12627ac099d6c9abdc319656391278c3e45dd21` |
| `modules/support/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/support/knowledge_evidence.py` | 5829 | `sha256:f0dc9930f5e51b569548b5b0b35798f626892edcde0ad283f260e5183610fd26` |
| `modules/support/local_reply_generator.py` | 3442 | `sha256:fe4db3830daf24e4cef8278004ec46628909cbf57d7a67d934e8d3e078f07879` |
| `modules/support/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/support/ports/authorization.py` | 382 | `sha256:f8c87b95105c739c885c2a0c7d4dcc4a28a75c255669f9de77d4f64b4d954e65` |
| `modules/support/ports/reply_generation.py` | 585 | `sha256:bf86120b012580787bbaa0874fa0443e01f02c7e76719181d0469683f16e432a` |
| `modules/support/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/support/reply_service.py` | 12326 | `sha256:1c23b16f830006d377f8cfe44c0aad8642986997ce140e232ada21e498a16ca5` |
| `modules/support/reply_style.py` | 4982 | `sha256:b591cf9ac600b713dd18ae99f8b8a8ada26970cda979c629d2498d6af4bc7fd4` |
| `modules/support/service.py` | 11485 | `sha256:4185c82de63a03e63ce66a327774ef0facd4361959c9eeebda75c334ab73735a` |
| `modules/topic/README.md` | 988 | `sha256:95494c94fd3731226bbc2e92678b83f43e4c2ebcc617f3cd0e2076881a5e6923` |
| `modules/topic/__init__.py` | 1130 | `sha256:ca3ce6c595e7e32999bb306bb53dfbde38b450f6fd459ebea7522dbf59500c0d` |
| `modules/topic/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/topic/brief.py` | 45273 | `sha256:ccdbfe0e09d3974a576fe09032182c249a381e3d2a25e78304b74572242ebc20` |
| `modules/topic/calendar.py` | 13082 | `sha256:253693b79f35106f985c06b3329b672daacb31abc29eb2fb6732d3e33365ffa3` |
| `modules/topic/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/topic/evaluation.py` | 10904 | `sha256:31941a68e80f2489bcb08c0e13617ca8c6f25bccba8c1f27ced3ce3b180dd9f3` |
| `modules/topic/grounding.py` | 28253 | `sha256:57ffd2a62d209e47aa370d94449925416db36dbd39d1f96d39a5089cd47c038b` |
| `modules/topic/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/topic/infrastructure/brief_schema.py` | 2961 | `sha256:810b4cd62ed9c85eb87f309cc6c567e03f5fc8a56fc0ee5bf68510c581f01d89` |
| `modules/topic/infrastructure/calendar_schema.py` | 1636 | `sha256:5927eae5a02db0f04cf775f8dafd903eb7ca16e5b85f874495ace0a011cc3608` |
| `modules/topic/infrastructure/opportunity_schema.py` | 4128 | `sha256:3e4e1b4025c655e890513c1651aef0dab2e27654067932d6fb68607bebb0a79a` |
| `modules/topic/infrastructure/signal_schema.py` | 1588 | `sha256:e19c9add3d42e7e868fa4827d290e5103c6b2b38b943c2527f83cbb83fe15e42` |
| `modules/topic/infrastructure/taxonomy_schema.py` | 630 | `sha256:d0a39ce1a43cdb9ea617825bacf38e2b3aef4b7c7f78ea148461cec8b5b80cc3` |
| `modules/topic/opportunity.py` | 32397 | `sha256:7823c8be1110a0cf368fc492ad5af36bbf565ba9a56847aeafa90a88b715b74c` |
| `modules/topic/pool.py` | 34579 | `sha256:0b1f99c3868075d9efe77e27009f2bffc66fe704f3606cc24bcbf9ab04023c18` |
| `modules/topic/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/topic/ports/grounding.py` | 590 | `sha256:b7a216dd250c81839c8127fce310080e24898ac0d409b4407013ce4f9c7dc14e` |
| `modules/topic/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/topic/service.py` | 13810 | `sha256:fc50114a93806ca86502f54a7dcadc412193261e1e1b949839eb834c3602e2b9` |
| `modules/topic/signal.py` | 16232 | `sha256:3d532e3386e0dacd702c65d9d19e63fd2c6b9014b6406abf3e05b5b9feab0a9d` |
| `modules/workflow/README.md` | 986 | `sha256:506b415e138876f9129eb7d4804a55ca45cbdd2d8639fc1df8f2d73388c194bd` |
| `modules/workflow/__init__.py` | 339 | `sha256:23b497464e97fd28c5a52a14954f8b15786488d1918a9a4825faef47ff1850af` |
| `modules/workflow/application/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/workflow/dispatcher.py` | 18018 | `sha256:32a06d410979efeef4ffebb0c3fa72d159d964ee3675ee66e896e6ebdd735b0b` |
| `modules/workflow/domain/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/workflow/infrastructure/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/workflow/ports/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/workflow/projections/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `modules/workflow/service.py` | 10085 | `sha256:d9d3bc0c365a45941d9a804018502207bc9a4366c7d55a0c9917e904c5ec854c` |
| `orchestration/__init__.py` | 1679 | `sha256:f28b80473faa5067b5f74931f0eab582f59115f293d12b19fa7529236c61e145` |
| `orchestration/checkpoint.py` | 10239 | `sha256:3bac1accaf29fd0efb0340280846212353f2568994901170fdcc6d7e15cf39fe` |
| `orchestration/checkpointers.py` | 286 | `sha256:f3d1f9d438a35d3890da377ffb371f3124ca7f0b3743709d16e1a79b09b6d004` |
| `orchestration/content.py` | 2649 | `sha256:e3805805477c65c6197ff1d9671c2dc685cbf29fc61ba07cf9141f449b806b30` |
| `orchestration/distribution.py` | 1122 | `sha256:c852a35374868ded312e4d5291c0c8c65315373ebf2a15c4a066a494d077b40b` |
| `orchestration/errors.py` | 824 | `sha256:09f9dd7bf22f52cab68c2417769fa962c82f0a34d1ff3d3b34ce8f2671b9afce` |
| `orchestration/evaluation.py` | 1462 | `sha256:92d3d0c8b9f5d645e04297fbec5a94093873ce0dee5566f50d954a458a3aa14d` |
| `orchestration/feedback.py` | 1561 | `sha256:ad9204de61ebf5d9988561a308a3749f64f94f525ddfb8e1dc0f399e7509a526` |
| `orchestration/graph_registry.py` | 206 | `sha256:a79c62992347ba1e5e989ee2c92b6862ff8e76b6b72c9ed70f328eb847b4e57b` |
| `orchestration/graph_runner.py` | 205 | `sha256:325f2922537e5160c183c90f5e5d6271122f5341bb869da0d71234e36abeea50` |
| `orchestration/human.py` | 23258 | `sha256:6625c429f18dd2705085e910e90b09ef7f5b6ee91008820ffc64fc078f4e7127` |
| `orchestration/langgraph_adapter.py` | 5475 | `sha256:514509c5a52ecbea9e6fb69313dcd693d84bd65c8a8b2605317e649c24407c9c` |
| `orchestration/nodes.py` | 5504 | `sha256:e7c6b4d3cd1c9156b8c33c178bf300b256ef902d040b979dcb4d984109e0c607` |
| `orchestration/observability.py` | 1402 | `sha256:1f778e56ab06f2124a3bbc34ff99b8b30feb93c696180c283cef88c97ab730b3` |
| `orchestration/persistence.py` | 25677 | `sha256:328a37a0ee7556c31aa445aaf448813c0bd99bbc0923fdfbf4fbea34cfd9203c` |
| `orchestration/reducers.py` | 772 | `sha256:ed10203e8f4003611e1bfcb4f6b06699513fceddcbe74c92f977985bd3fe8899` |
| `orchestration/registry.py` | 4718 | `sha256:d6604e1235398784b8c389bd4a970a097d4047a6bb0b5cde4431d7a0311a906d` |
| `orchestration/replay.py` | 2531 | `sha256:531a0aa030cf5d825518a611fbd41d4409b9ce41b2d154f169b3a0ece53aa68e` |
| `orchestration/routers.py` | 1087 | `sha256:9cf9c3def6c3d6419bec517954938f9b3f84c22d94b5b28803972c429130df88` |
| `orchestration/runtime.py` | 40161 | `sha256:fdc0f1e8682c8c67743ab99c747e2dfa8249339a3cf21a36c267888f058c3a87` |
| `orchestration/state.py` | 9253 | `sha256:23d666fc81d8b9a3dec7fa3856b0578cd98daeb7b708ed6a697a7723a633774e` |
| `orchestration/state_lint.py` | 1154 | `sha256:a5abb2d4338defa1a1888ab59d4786d5b0bc2b0f615025a2e02bb24736f2a92a` |
| `orchestration/task_bridge.py` | 2698 | `sha256:5c029be19c2f811a4705c516b8911ca0a6a58e8b3f68de9687265ec17baef7d9` |
| `orchestration/topology.py` | 1348 | `sha256:1d7e090c957f9a8b56753ea32d37b3935539c8d907a1a68f9b667e7de67f4ce4` |
| `packages/contracts/README.md` | 1995 | `sha256:47cc427793e832ae0a53d412a3b8f835ed1c2b25b8808f0238e0907e1bf13585` |
| `packages/contracts/browser_media.py` | 437 | `sha256:e7768b5f420f404c526d567c9806cdde50bd96837c2e81430214a04a5dcccb15` |
| `packages/contracts/browser_state.py` | 2656 | `sha256:57064b74d460f546daa2ef623136c5e4cd91c22d002b1d8ac88663a9f19ddc6b` |
| `packages/contracts/content_studio.py` | 2024 | `sha256:5209771acb5953ecc7b4423f9b7f7bd484d7b8259300ab7fe20a3e39b993f6fd` |
| `packages/contracts/events/README.md` | 194 | `sha256:2a610edece9ceefce1be8d0453c1444acf7fa65c55b60cd9868cbc73ff160886` |
| `packages/contracts/events/account-connection_changed.schema.json` | 1804 | `sha256:6cfc5f528de4bb3ce3f4bb59a8c30d0e5a065b461db339fa70f22037175d72a9` |
| `packages/contracts/events/agent_run-completed.schema.json` | 1784 | `sha256:4fa7a52c952cb8b8c155add472adac8110100bed61645fe7c2479e2250fc19e8` |
| `packages/contracts/events/analytics-asset-observed.schema.json` | 2398 | `sha256:e9ff70cf19fb946452485bbc1161541d376d2395c790e33d1d1a5d2b7e4ea086` |
| `packages/contracts/events/analytics-content-observed.schema.json` | 2512 | `sha256:0294a61e50efa6663c4e23edcc03cc6a8eee9f1c56ed448404e560d8050a7912` |
| `packages/contracts/events/analytics-cost-observed.schema.json` | 2667 | `sha256:2991b9e456c6ddb9eb375f900d758b398c32c2d7ffd5ba0cd03ecf114d0d5866` |
| `packages/contracts/events/analytics-geo-observed.schema.json` | 2446 | `sha256:0dc2ec2d6eaa14d077d364b4b57eed60ba4498edb2c478eb3b4926f3906aec3e` |
| `packages/contracts/events/analytics-interaction-observed.schema.json` | 2515 | `sha256:6f0fb8b4f4aaed5f33f609b04b0f51ff9a934e560c4f3f9c786abb018e7e8799` |
| `packages/contracts/events/analytics-kpi_snapshot-created.schema.json` | 2339 | `sha256:d1d3a40cd1a1b05db00d1052ac7c1d1d1545cb4aafbf9b4be37c1ffe4ec8c77b` |
| `packages/contracts/events/analytics-publication-observed.schema.json` | 2434 | `sha256:f41ca91e75c3850173750b709478394ab14f34c977347a77e29a4cfd8ae2e042` |
| `packages/contracts/events/analytics-qa-observed.schema.json` | 2495 | `sha256:c8a1694697410fb6d43e8ad31d716b16e05e895c028a286aae277d0a1a709084` |
| `packages/contracts/events/analytics-risk-observed.schema.json` | 2667 | `sha256:9fc05519cae7fec6a68885044bd4425c931b832fb252cca0a25ce67c5c15de44` |
| `packages/contracts/events/analytics-support-observed.schema.json` | 2445 | `sha256:10a06ccc2260ae1cc1d492e2fd20b08c50d76bafb7cbe042da534bc8fb54deb1` |
| `packages/contracts/events/approval-approved.schema.json` | 1777 | `sha256:657a12d38eb6c87f9e9d838b54325d8d0d841ac5a2dc8a4b55da408eff646117` |
| `packages/contracts/events/approval-decision_recorded.schema.json` | 1804 | `sha256:85c021d84060fa0f2d59a35c73519155ac6d2855e414c294fa28d84f241dbbf0` |
| `packages/contracts/events/approval-expired.schema.json` | 1774 | `sha256:18804eda94d2a172f1a71d383928931d99c46eb4ae2c6e49c442fecddb4a5654` |
| `packages/contracts/events/approval-recorded.schema.json` | 1778 | `sha256:a7c53b464df20eaafb324eaaabbeb3aaef56de8120100d15e4d82e5054e293ef` |
| `packages/contracts/events/approval-rejected.schema.json` | 1777 | `sha256:3b46c6a81fa1a1cc39ff1b9275c4bc190b41fb255c667a7114c36a9076b1e95e` |
| `packages/contracts/events/approval-requested.schema.json` | 1781 | `sha256:13f38820d34fe0c6c664fdea8cdff3d9e84104dbbfb6f453b90d37e509c0d399` |
| `packages/contracts/events/approval-revoked.schema.json` | 1774 | `sha256:202e2435db7927f9e102f0f6874dc209c37b3f4011110ed8631a0905af7c8c22` |
| `packages/contracts/events/asset-approved.schema.json` | 1768 | `sha256:76e3eacd02efa986b78b9ef2f91a0b3cb825434293bb085c6dbb652b6d5961af` |
| `packages/contracts/events/asset-blocked.schema.json` | 1765 | `sha256:2f59876b560d29dddd28b5229372beb9ee5fac42734dbccfaf6f3bbb867dc0ae` |
| `packages/contracts/events/asset-created.schema.json` | 1765 | `sha256:2820b5ed2dde12beb8dc368e8daf13afbe5c65598f47fdc3922237589449e969` |
| `packages/contracts/events/asset-qa_requested.schema.json` | 1780 | `sha256:292880c1113e3d40a0bce378ab714eb74d75c35f54c3ea42f87db8d1539127dc` |
| `packages/contracts/events/asset-render_dead_lettered.schema.json` | 780 | `sha256:1d2b07fed79e5c4236bc54433d2c588a8d052b98db4914a75cba32e552b4cc03` |
| `packages/contracts/events/asset-render_failed.schema.json` | 833 | `sha256:a2d258a6d68085391936b305fe4b72fc3cf52e7b8ca14a076930d38248bc1857` |
| `packages/contracts/events/asset-render_retry_scheduled.schema.json` | 860 | `sha256:d64278b251b5be28c9265419ed85e7972d3ca0fcbf42b71368e75f3958552881` |
| `packages/contracts/events/asset-render_shot_rerendered.schema.json` | 921 | `sha256:884024dd354dff7c6aea330cb87d8e9b071f9f297cda1eb84ebfb4480fe171cd` |
| `packages/contracts/events/asset-render_started.schema.json` | 1786 | `sha256:8f70d49225fa0af506b051ae67b2673519e401f51204277bca5c0d192859f090` |
| `packages/contracts/events/asset-render_unknown.schema.json` | 825 | `sha256:b88a75693d58cb7fbd7b0751270148cb9832b46d1acfc0311978a4501bf71656` |
| `packages/contracts/events/asset-root_changed.schema.json` | 1780 | `sha256:d476f062cd9f15938c70acd1050b8ee2adbdab39f1365be868a005b617e372c4` |
| `packages/contracts/events/asset-withdrawn.schema.json` | 1771 | `sha256:d21bf3cb925b0b2def975aea8cf8e591039390fb7e358e576ec41dd3d92fd00e` |
| `packages/contracts/events/canonical-evidence_requested.schema.json` | 1810 | `sha256:292fcdb6f53904a30eb03a4df3e0f4bc283e2c11c5c089898f6aafb15f7d6fe4` |
| `packages/contracts/events/canonical-fact_checked.schema.json` | 1792 | `sha256:415c947b00d78bfd40795dfd9b52867ff3a7d142ba698df407d8275ef39f43fb` |
| `packages/contracts/events/canonical-version-approved.schema.json` | 1804 | `sha256:0be0972f1e8f06e2fe5896e07c0e58bb005cb4372f0ac27ccaf2527885cb15ea` |
| `packages/contracts/events/canonical-version-created.schema.json` | 1801 | `sha256:73665334f27db9c362e8feb5c5a30ffe5dc7df86b9b38c84ec6ce748c0524ad0` |
| `packages/contracts/events/canonical-version-superseded.schema.json` | 1810 | `sha256:f862fa43bdcb866493e308a8d64b8c5b96c17552d1236785dea3ef50ea6d2ee5` |
| `packages/contracts/events/canonical-version-withdrawn.schema.json` | 1807 | `sha256:4fe8445ff54744dd8cba4517daa796bdf1e5eac79693d36cd87a66e5301b0766` |
| `packages/contracts/events/claim-created.schema.json` | 1766 | `sha256:2169d0014fa6553d4cf1399f3b0622c8b0ede3a277c560b5f48f40ed1a80d275` |
| `packages/contracts/events/claim-freshness-changed.schema.json` | 1796 | `sha256:c2cf46d8bbc5aed46d9465ca017facfce828da1cd0f2273aa56b7afc66e1a1e6` |
| `packages/contracts/events/claim-verified.schema.json` | 1768 | `sha256:34164e5912c22c1035bbc8087b858b3a43b5b0e8af4ea2fba61d7b21cf196412` |
| `packages/contracts/events/claim-withdrawn.schema.json` | 1771 | `sha256:92e4c8639421f0f94fd1943cfff032550b2df98eabcb4418126e240df66bdfa4` |
| `packages/contracts/events/deletion-completed.schema.json` | 1774 | `sha256:cede416dc3d82ada375f9629312434246b69efb2874fa10889d4012c286557b8` |
| `packages/contracts/events/deletion-failed.schema.json` | 1765 | `sha256:a04aeada7e816da3b3cef4068e72314f6a7f58a91ad80d5da198aae8804c8c8c` |
| `packages/contracts/events/deletion-partially_completed.schema.json` | 1804 | `sha256:1002666de2780e659a0c7b1f960be86ddf40d381ce5ec64231e4ccf7c2a274ea` |
| `packages/contracts/events/deletion-queued.schema.json` | 1765 | `sha256:60447c43b161045dfaa3657f84809ab355293f918939a6fd28de3f0c78a4a037` |
| `packages/contracts/events/deletion-started.schema.json` | 1768 | `sha256:40ad907fc5e1208cdc6dcf7def0dad973b87696660c9df84affafdf0968b416a` |
| `packages/contracts/events/delivery-attempted.schema.json` | 1783 | `sha256:48e0ceb812a6f993b578ce23f02b5949a585c2b43d69e834b855ae5b05a9b0a8` |
| `packages/contracts/events/delivery-dead_lettered.schema.json` | 1792 | `sha256:448924c948a676a3da8b94a02a3e79b11e726872e4e90978ac5ead5586b7abf5` |
| `packages/contracts/events/delivery-failed.schema.json` | 1774 | `sha256:b077a40be1ecbdd935b902f956f09c6ad2069474130fcbc655bdecafe9de5bff` |
| `packages/contracts/events/delivery-retry_scheduled.schema.json` | 1798 | `sha256:93ffa339e4585109f81742e450943e8306371868a25b4733b88ceb0347ecada9` |
| `packages/contracts/events/delivery-simulated.schema.json` | 1780 | `sha256:a0402998e543ad9bea3011130d05d48c331ec80a44a5ec36aa946b0c79cdb4e1` |
| `packages/contracts/events/delivery-succeeded.schema.json` | 1783 | `sha256:1638d23c5d3d616ec981b559f93518d65bf1457e38fb18cbb3b534b76a89d25c` |
| `packages/contracts/events/delivery-unknown.schema.json` | 1763 | `sha256:f68e310255eb73f0b1903d040674813d84aa03a030173d06d9b96b0b60a5224b` |
| `packages/contracts/events/delivery-unknown_resolved.schema.json` | 1790 | `sha256:10fafece2207927dd10013cb59a58bbe39661cf6aa82bd970d9ba6164fb87653` |
| `packages/contracts/events/distribution-target-created.schema.json` | 1807 | `sha256:dc8fbbffe7b8f779c0d3c0449bd5fec95bb3357d7ce7e859c2aa166d0cf680e7` |
| `packages/contracts/events/distribution-target-retired.schema.json` | 1807 | `sha256:ddefd05da983afbc6b78aacfaa49c9623afb46899a3fe1d8377ac5d38c6aa475` |
| `packages/contracts/events/distribution-target_version-activated.schema.json` | 1837 | `sha256:b8b4ae3ce7bac1a9416ef28fb8378928d0fc71c7d6778e87d1dc4bd8ef42dfe8` |
| `packages/contracts/events/distribution-target_version-created.schema.json` | 1831 | `sha256:f85559f41b29aeb98e32f1f74b8f04560ee4f8df7249775adbdb1445e627659f` |
| `packages/contracts/events/distribution-target_version-retired.schema.json` | 1831 | `sha256:6ffafbaea0260e578833eb21728c07228ab8b81a58b8b233160c83c983ec06a6` |
| `packages/contracts/events/entity-activated.schema.json` | 1774 | `sha256:63aae440e4e652b53d262ab4876833814bc9fe65afdca0f99c003d6fabb5858f` |
| `packages/contracts/events/entity-created.schema.json` | 1769 | `sha256:c6e024d1254a6c1495181b9ede8de00e9df590cebba47702cb1a0b3ec658f3de` |
| `packages/contracts/events/entity-retired.schema.json` | 1768 | `sha256:1b2672a1528cd329fc81488c84dd488ea8bbfab8fd1ad79f946fc2e057a8138d` |
| `packages/contracts/events/event-envelope.schema.json` | 1984 | `sha256:f5c58e868c857b2524828a19ab80586787f0ad9bd760f6711ee2fc3a6133e7ec` |
| `packages/contracts/events/evidence-captured.schema.json` | 1778 | `sha256:0e5222d5e4c2550b08792130eef25b4220dfca66b7be02c5404de6a359d4db4b` |
| `packages/contracts/events/evidence-invalidated.schema.json` | 1786 | `sha256:910b654489c16513969e63258663d1a7cffd9b602ff185b9f1fe824ad40c7184` |
| `packages/contracts/events/evidence-validated.schema.json` | 1780 | `sha256:0b57d93abc4906f5143816fb6318499329a8b910cd6a6361d5622acd72f4f665` |
| `packages/contracts/events/export_package-created.schema.json` | 1792 | `sha256:2265383c634c3fe1b550274c4ff875130f0ffb03914282747f1cf9bb44bce92e` |
| `packages/contracts/events/export_package-expired.schema.json` | 1792 | `sha256:8c2a4d86a00d9dc20ab5642d10f8bf5db63e3bdf3f44d090f7bf1068c56c5f63` |
| `packages/contracts/events/export_package-revoked.schema.json` | 1792 | `sha256:b120b7bac58366fe6e35adbf89e76b56a006eae03d3e8fc51edbed52d12e4258` |
| `packages/contracts/events/feedback-action_approved.schema.json` | 1798 | `sha256:9820cc9ec8504a7e144da272cd699c554e62cf9ba2e46c38a170e2964f5fe094` |
| `packages/contracts/events/feedback-action_cancelled.schema.json` | 1801 | `sha256:43591b3f56af46599cc70f55036ff2382d15b556f50da64e00015029eaf980ec` |
| `packages/contracts/events/feedback-action_executed.schema.json` | 1798 | `sha256:bbb0e1129e2382c711c816e7b7db21729f0582682521bb2db92f1c9ffdab5a83` |
| `packages/contracts/events/feedback-action_failed.schema.json` | 1792 | `sha256:eae52b883a7e021bab87846e9a39aa8cb3e6681f954c6c207e20b5ea6f5924fd` |
| `packages/contracts/events/feedback-action_started.schema.json` | 1795 | `sha256:c7c93c9902e69e1dfaf7abae299ce82c6ce01df2f0917408932bc2e9749148e5` |
| `packages/contracts/events/feedback-approved.schema.json` | 1777 | `sha256:6b8d66f933467e913f916c8fa77cc8d358d4811f923bf82518dac23e3fb0b838` |
| `packages/contracts/events/feedback-executed.schema.json` | 1777 | `sha256:5a076601e380f628f0c9ba384771539fa8a64c3a8aac5a805d641dbda70db6c9` |
| `packages/contracts/events/feedback-expired.schema.json` | 1774 | `sha256:74f0b3cd2641ddbb1d44c2423d43ad546e869d929c59caf96c20cc674e575f0f` |
| `packages/contracts/events/feedback-recommendation_created.schema.json` | 1820 | `sha256:a170c8a09e450a1c69271b76ebf82d55f3a479a4edddcf491283c76e3c8351c4` |
| `packages/contracts/events/feedback-rejected.schema.json` | 1777 | `sha256:404130a583004b4b1f94d3b5cdad652878eb9983754762f73b80a9606ffac2e9` |
| `packages/contracts/events/geo-fixture-activated.schema.json` | 1789 | `sha256:16382b57dfbe9b52c025272730abe10b78f1ba6effa55b52b0d12def6c2f6c09` |
| `packages/contracts/events/geo-fixture-retired.schema.json` | 1783 | `sha256:ce69abc0f780d3bf070bd583caf57672f1bed62cb434d25ea3b2cda6ac70cbb5` |
| `packages/contracts/events/human_task-assigned.schema.json` | 1777 | `sha256:d09191247bd854b47cad96a1d932e7a1ff3fcd7cfe77d4ff42121e168b6cde94` |
| `packages/contracts/events/human_task-cancelled.schema.json` | 1780 | `sha256:96baa42f4db9d3a2ed8fc1d79bde34a229b571accb46ea8767fd8cabdbd77274` |
| `packages/contracts/events/human_task-claimed.schema.json` | 1774 | `sha256:3d7a945fbd849769f0c5f9be68654b125be673997ca91ad17b6994b5085f3ade` |
| `packages/contracts/events/human_task-completed.schema.json` | 1780 | `sha256:063ab2ee0be5ebf44a5f0f1280307ea2ea1b547099130e96f2bcf5bd1ec6f763` |
| `packages/contracts/events/human_task-created.schema.json` | 1774 | `sha256:1ff277c3888729bf1e69613c2c1bbd6178a8e04b5df5eeddfb49a3e8b0c930cb` |
| `packages/contracts/events/human_task-escalated.schema.json` | 1780 | `sha256:a47e440ff8f214009b5b0e89d35eb2a2c6ea201fa8020bc5941923d3c47caf09` |
| `packages/contracts/events/human_task-expired.schema.json` | 1774 | `sha256:02d491867d2fcd8ad0e6f93c44abd621beac3c05de9a774c9958b7c8f35a2ee7` |
| `packages/contracts/events/human_task-rejected.schema.json` | 1777 | `sha256:1781c720d3d1fa14dc244607aeec068bab2b2fd9b949eea86f2c3a720f58cc31` |
| `packages/contracts/events/human_task-started.schema.json` | 1774 | `sha256:74df4da1476570923c2de191048bd4caf6d1aa8d863b77e60c40fd75111ac33a` |
| `packages/contracts/events/human_task-submitted.schema.json` | 1780 | `sha256:2a9753faa9da615cc8cad47aea8b98d8e87dc92ee18c5786affabb666392ca9f` |
| `packages/contracts/events/kill_switch-paused.schema.json` | 1780 | `sha256:0e4277e6578d4bbf93c1563e59265adfdf3849aa1c9ab08f2387875e76b1e027` |
| `packages/contracts/events/kill_switch-resumed.schema.json` | 1783 | `sha256:441be03e07465f8d6d25ebfce427ab1f2996ea5615455531f45f407caaf825e9` |
| `packages/contracts/events/knowledge-core-activated.schema.json` | 1798 | `sha256:410899c302ea2873df33346f3ccbf067add12d34ae1435602b7d03d188cb05e9` |
| `packages/contracts/events/knowledge-core-retired.schema.json` | 1792 | `sha256:69f5e64b601e9c827209dc8db6a6623845dff2c4735612b5a05e7878565c2381` |
| `packages/contracts/events/knowledge-core_version-changed.schema.json` | 1816 | `sha256:5d2f863b7d48eaa5bdc86025eeb3bfab1378cbcabbaec67623d2a7ad6d82a1e0` |
| `packages/contracts/events/knowledge-core_version-verified.schema.json` | 1819 | `sha256:2754a3be123cf5cc5bac5b98beab0824bfbb72547979fc9f7823b30f76f1efde` |
| `packages/contracts/events/metric-definition-activated.schema.json` | 1807 | `sha256:3f3250921eec336d9d741a10523791068bc81e2c7e4ab00511c90be4f834cf56` |
| `packages/contracts/events/metric-definition-created.schema.json` | 1801 | `sha256:8e1f61a0350172a32c6994e4e4078e6937c794eefec74ee24d058d70437673d0` |
| `packages/contracts/events/metric-definition-retired.schema.json` | 1801 | `sha256:34de5470dfbeb16b835e6b1676e61f90768270039e252a8035056b0a497748c1` |
| `packages/contracts/events/model-call-failed.schema.json` | 1778 | `sha256:9a9af9456c968d1b0ea9d995d2ac7f82f66637ecd446035b3c6938bdc2528100` |
| `packages/contracts/events/model-call-started.schema.json` | 1781 | `sha256:a0fa292f48fcff1635bb2205ff63e9ea2bf51bb466b8f556fd1160aacebebad2` |
| `packages/contracts/events/model-call-succeeded.schema.json` | 1787 | `sha256:facf26990df8a8c854b9798b4ca81a993458538fdeaa8ac9e3280c03aad3af9c` |
| `packages/contracts/events/observation-recorded.schema.json` | 1787 | `sha256:f021498741379fac0c4c9e14a9afca2732a565ec53533010d3af42f4a83fd60f` |
| `packages/contracts/events/outbox-dead_lettered.schema.json` | 1780 | `sha256:2f4cc5ec6e7c8183768e27bc495199ecebd1b65f4f5d15b61b3ce741de464e89` |
| `packages/contracts/events/outbox-failed.schema.json` | 1759 | `sha256:adef6b778e7e47e821609eac7437614506de617bc465b81e757af82f9879c396` |
| `packages/contracts/events/outbox-publish_started.schema.json` | 1786 | `sha256:e3d3820b68fd777c61393cf9bf49aa670ed8a9fcbccfcbabce745787d0e7d781` |
| `packages/contracts/events/outbox-published.schema.json` | 1768 | `sha256:333d5a3c8a6b83d8af516504f3a4b55ca58b16b7d5be20f49fa5c9c8acb80576` |
| `packages/contracts/events/outbox-retry_scheduled.schema.json` | 1786 | `sha256:4ea8008eef80a83222a1c350ce89d143c8f062f63093a481f790a13107f94ae1` |
| `packages/contracts/events/policy-snapshot-created.schema.json` | 1795 | `sha256:dc4825dac3cea1d1f70b183a88e9f035fabec6174ef8878429da7fc7d59aaf62` |
| `packages/contracts/events/policy-snapshot-expired.schema.json` | 1795 | `sha256:4be9ce14ed3d66fad797921e98d8463f9e6d3ae7ff367af3c5d6bdba49b151b4` |
| `packages/contracts/events/policy-snapshot-revoked.schema.json` | 1795 | `sha256:e8cb4ba37c591bcede417ca0da2cc4ab195fedfa8edd521f8d2bb04d6870db3f` |
| `packages/contracts/events/publication-acknowledged.schema.json` | 1801 | `sha256:f4c7b5bfba310df4b1512a2d49ce6c20f156e25ca578bf8ce20c544dca24dc61` |
| `packages/contracts/events/publication-blocked.schema.json` | 1783 | `sha256:b5e3ef53193c80d254384f364bca707bf585d756c0acbd079db217f322a688d8` |
| `packages/contracts/events/publication-cancelled.schema.json` | 1789 | `sha256:4cf79eb0719f101f627962d21c5872ad7e24c60edfa7ba812d6704170c79f822` |
| `packages/contracts/events/publication-dispatched.schema.json` | 1795 | `sha256:5cb272d3bf96d910c34fecbe9efa44634a637471d9ec2ad628eb732a60f5eda3` |
| `packages/contracts/events/publication-failed.schema.json` | 1783 | `sha256:7e59ce50b237c36cb00356b624b4c88a2371564d30fa9986a9339c8b9a6a5afc` |
| `packages/contracts/events/publication-published.schema.json` | 1792 | `sha256:be3c124777e0c80ac2af8fd8c86c252ec1fea563741ecff3d561cb3cbd1b5d7f` |
| `packages/contracts/events/publication-queued.schema.json` | 1780 | `sha256:6ca907242a154b32fe453e967696ae8a341b254b5fcb6b5fd1e0488891ef69fa` |
| `packages/contracts/events/publication-recorded.schema.json` | 1786 | `sha256:cc1217300425458cdf1dc8e23821451f83089aa5e004b2adcca83ee0d3ac1930` |
| `packages/contracts/events/publication-removed.schema.json` | 1786 | `sha256:688bcf72ad72eab328743e452a1e08441b8a9cbb926ae8dabb674fe884289cb0` |
| `packages/contracts/events/publication-unknown.schema.json` | 1772 | `sha256:5e0ece177be204cfd81c1fdf26ac215202f050efd0cafda5c8606fd4767363dd` |
| `packages/contracts/events/publication-unknown_resolved.schema.json` | 1799 | `sha256:ca1d905d346fdf280c458b33b78bfb885a65b7d566b04f6316ed025624c718a0` |
| `packages/contracts/events/publication_intent-ready.schema.json` | 1798 | `sha256:0df5284e373afcc6750e3ba434a48782f615a4950e3e639c2398020b2dd88dc0` |
| `packages/contracts/events/refresh-requested.schema.json` | 1777 | `sha256:c4e8af5aa82e57c51d86ad794a1309dede8a5163ffb1604e6d619594e21255c3` |
| `packages/contracts/events/region-profile-created.schema.json` | 1793 | `sha256:911de4d7ab7cb7f92785f1d87b82f994183740be8a8cbdef5faf697cff81909d` |
| `packages/contracts/events/region-profile_version-activated.schema.json` | 1822 | `sha256:e2d0b5550cf5e29d59c3ba5727bec9411182f30c6b705870fa0bbbdf90ae79ba` |
| `packages/contracts/events/region-profile_version-created.schema.json` | 1816 | `sha256:e49e6a0dff04ef3feb685ff3d6756c46df9862ce9d251707515824e93542bd4a` |
| `packages/contracts/events/region-profile_version-retired.schema.json` | 1816 | `sha256:922cef5600c71ec31f012f49ab3c047024da7082dc8688594ed5b843133c6c2f` |
| `packages/contracts/events/rights-version-complaint_hold.schema.json` | 1813 | `sha256:4df6b11f0f97604243b0dcdd8135832cc5b2d5f1ae34fb058d9180e66c6ebd2f` |
| `packages/contracts/events/rights-version-created.schema.json` | 1792 | `sha256:fc75f273033ff63c00aeb369c5323030634b6e70f7d287bf9e07f9def50b0cec` |
| `packages/contracts/events/rights-version-expired.schema.json` | 1792 | `sha256:cce8f4cae85a479cfbfc9233d49f513e382726927a24da0618a243f34e6731de` |
| `packages/contracts/events/rights-version-revoked.schema.json` | 1792 | `sha256:f2970d41925be46d96d800ae21cbeed6190bd62991284f194e6a5ae78baa92ba` |
| `packages/contracts/events/rights-version-verified.schema.json` | 1795 | `sha256:cd05431251b0f13b12dfb1b4a55b51178a0aaa26f811a7dc6379b47253f22c37` |
| `packages/contracts/events/site-page_version-published.schema.json` | 1807 | `sha256:32b993b1cf8102c3a44cc7b2d5f3de8fe0bef52647f789cddf96584265e8a00d` |
| `packages/contracts/events/site-page_version-ready.schema.json` | 1795 | `sha256:24773957c601d0eede53c516155e97ee3819c19767a6a3674657e72cf34422f7` |
| `packages/contracts/events/site-page_version-rolled_back.schema.json` | 1813 | `sha256:5fb0efe7fb0f3ff8c81ab294c153c6c2b52e47355156daeb6a04994ce157ba1e` |
| `packages/contracts/events/site-page_version-superseded.schema.json` | 1810 | `sha256:b4564df2e1507e14fcfb88c00fd2dddb82c2f3270dc4ddd223d05ab01e98616b` |
| `packages/contracts/events/source-blocked.schema.json` | 1768 | `sha256:f0ef16c8bb7a495f03f6af6554aba648e04cb35fbcf43d180ce855d252cc1343` |
| `packages/contracts/events/source-expired.schema.json` | 1768 | `sha256:e5fb0fd8489652d8c5ee5c297f68f4d598be45a5f693b41da3eea6beb70c0d2b` |
| `packages/contracts/events/source-ingested.schema.json` | 1771 | `sha256:2b0e14439697cd8708f59e550dff733b5259e81f0b89dfa4469cc5ac2dd24112` |
| `packages/contracts/events/source-quarantined.schema.json` | 1780 | `sha256:b868b9aaf1454e8c22abdb7865e361504526ddaa7d305c3cd3b9004d3384dbf5` |
| `packages/contracts/events/source-revoked.schema.json` | 1768 | `sha256:3510b82e8d31ef21a5e2073b05faa3878001928b0bb0ce6725e0d29e233bd7fc` |
| `packages/contracts/events/source-snapshot-blocked.schema.json` | 1795 | `sha256:eed43aac463bd4d8f0d759208490e48f13e645b9586dc3a02dd095381a391e8a` |
| `packages/contracts/events/source-snapshot-expired.schema.json` | 1795 | `sha256:fd81118cf0685a1fe20f056e417d806308366e06c49a3ca8252b4ecbb4771690` |
| `packages/contracts/events/source-snapshot-quarantined.schema.json` | 1807 | `sha256:9c72f86306212a8ca1b553c952ff0313335198e2bbcd0bbde4ad6a05a0f97407` |
| `packages/contracts/events/source-snapshot-revoked.schema.json` | 1795 | `sha256:e377944ef344d68854f292384bc4593e6680a7d72ee44646e98b690b78aff4ed` |
| `packages/contracts/events/source-snapshot-usable.schema.json` | 1792 | `sha256:360240ae674a3d7b5402699a3eab675770afbc7398e9fb88e29cad8779acf6fd` |
| `packages/contracts/events/source-usable.schema.json` | 1765 | `sha256:95f920ffdbf77c6c7561bede19669caaab4fd8220a76f53bad54aefac0cc9e82` |
| `packages/contracts/events/task_job-cancelled.schema.json` | 1774 | `sha256:05f5db780dab187b79f30ccd740220f83f924b47e36172219853e452f5025834` |
| `packages/contracts/events/task_job-dead_lettered.schema.json` | 1786 | `sha256:a1dda956927c4b2f867079ccc938149e52b0c91c93a53acb2e32c34f72405aad` |
| `packages/contracts/events/task_job-failed.schema.json` | 1765 | `sha256:001629edaffa4cd5d68dc1d84928e8dda28db159719b36a935496089acdaa6c3` |
| `packages/contracts/events/task_job-leased.schema.json` | 1765 | `sha256:3513998a39d2ab65cdd1815301b7cee05102647225f7e508a3a77225d9087857` |
| `packages/contracts/events/task_job-queued.schema.json` | 1765 | `sha256:8f7787dc9422cdbec0e3ee867c2b3ce697406d2d7f548898554629d754940ab9` |
| `packages/contracts/events/task_job-retry_scheduled.schema.json` | 1792 | `sha256:9796097d1d50f768d811297779ba1a30699fba426982975cacb40eecb0b52b68` |
| `packages/contracts/events/task_job-started.schema.json` | 1768 | `sha256:b4d907180e057ddf45b5094040d23f59a972a4348fad6dc5b43d0cfe312727c9` |
| `packages/contracts/events/task_job-succeeded.schema.json` | 1774 | `sha256:bd3c044046afabd97eff463f63fa4fb74276a1e92de3d0b16b7c3086a10cd5e3` |
| `packages/contracts/events/topic-brief-approved.schema.json` | 1786 | `sha256:433da91299e8569d9c6788b47b036fc1011c97360ca60ee7811971249cc2be74` |
| `packages/contracts/events/topic-brief-created.schema.json` | 1783 | `sha256:7f4ebe2a7acf5f25e32660dc6910e98cdcda2e480c767e447036760829dcfd96` |
| `packages/contracts/events/topic-brief-deferred.schema.json` | 1786 | `sha256:eb6b63d5829a68128ba968c5307108993860d08bb09ca25c5fe45dac8ba2a9f8` |
| `packages/contracts/events/topic-brief-rejected.schema.json` | 1786 | `sha256:eaae6df0866dd42ccb7d14dc0e505e02b069b371d89f5bcf48a8603f302f3a1d` |
| `packages/contracts/events/topic-brief-superseded.schema.json` | 1792 | `sha256:bc652d86ddb326aba6a87d8d37d7ab838c393a32da624561f9847bddb7d8d001` |
| `packages/contracts/events/topic-monitoring-started.schema.json` | 1798 | `sha256:43ca967ed5b277f42ea1e89474052db23d472f0fa4ebe0584737aa4451132d15` |
| `packages/contracts/events/topic-opportunity-approved.schema.json` | 1804 | `sha256:388c51429e2900566b029c3f19e7c73aba20b5fe5f10179757e6fe4051af9554` |
| `packages/contracts/events/topic-opportunity-created.schema.json` | 1802 | `sha256:70bea54807a1e6151592a423ca1e719a1e071df935ed6be77f26f926a01f2a4e` |
| `packages/contracts/events/topic-opportunity-rejected.schema.json` | 1804 | `sha256:3ae9f8fd6c57acdecc68dfc0ad57567788e50fa9113777d6de166eee9a36a2fd` |
| `packages/contracts/events/topic-opportunity-scored.schema.json` | 1798 | `sha256:665409004b44c00b350cfc6b4be7bbd645949871be85830bda74aa63b2f2590b` |
| `packages/contracts/events/topic-production-started.schema.json` | 1798 | `sha256:524928b3f30bfb9bc61efe18d7d7b5cac80202ebdac06424eb1f63a655c1a686` |
| `packages/contracts/events/topic-refresh-started.schema.json` | 1789 | `sha256:fd46e693b2f84c0bd16922e4ff99fb8e9c04562addb4d0fbe364a98ca6094977` |
| `packages/contracts/events/topic-retired.schema.json` | 1765 | `sha256:dbbbb7340efe926ac1fe90ee90b35839ed2ec7791429b4d941e2d4e9a8dd9fca` |
| `packages/contracts/events/topic-signal-created.schema.json` | 1787 | `sha256:f3d01f62d7bd54a8dbba3805f93d0a613f42d61d56ad12274c6563d031f234d0` |
| `packages/contracts/events/topic-signal-rejected.schema.json` | 1053 | `sha256:dbec86ae3a753c37b636ae072d99dd77fc4bc2c27477b1000d0a78cb647f473d` |
| `packages/contracts/events/topic_signal-rejected.schema.json` | 1790 | `sha256:a5ddb266123d8a462ba6f52e60da058c746a56218d8e896b9bef053366bad04c` |
| `packages/contracts/events/variant-approved.schema.json` | 1774 | `sha256:6e11e9c38b695da95b0ed9ba9cdd38a59ce466e2fe80acc27013dbb0057da7d7` |
| `packages/contracts/events/variant-created.schema.json` | 1771 | `sha256:10d7a9da810424bf35e4c36d9e99963d6570e1b93d9aeb89d514a62f3be66aba` |
| `packages/contracts/events/variant-draft_created.schema.json` | 1789 | `sha256:a5ec592b10806da4d2e9cbf22234a7610a8ffc2db0628be5dfcdcf51070a9d08` |
| `packages/contracts/events/variant-localized.schema.json` | 1777 | `sha256:8b5c1d1e12b19a5f6dd29b4003cdb4d94191ca9b3668e81eb2d01bb7411eecbd` |
| `packages/contracts/events/variant-qa_requested.schema.json` | 1786 | `sha256:0dba4bf04368cf19b3c849d94ceb3d7707d130a3753cbee4337db617d0ebec9c` |
| `packages/contracts/events/variant-root_changed.schema.json` | 1786 | `sha256:a08e1aa606cb602a74af91247755632a139b7e02a4dd555c939cb317d35bd24d` |
| `packages/contracts/events/variant-withdrawn.schema.json` | 1777 | `sha256:e1a65edf7e2b3162a2af9104fac3e37356b72ac3ecb36a5c0bdefd9f6d685fd6` |
| `packages/contracts/events/webhook-dead_lettered.schema.json` | 1783 | `sha256:ba28aff3c728929e8adee8c31e14d5533dfae50da5376ba89be81f5febb57804` |
| `packages/contracts/events/webhook-deduplicated.schema.json` | 1780 | `sha256:8d29de882b89266dd47f5b41de861e6fb30ae58bf0dc2756b8f9e3f1027e3d4b` |
| `packages/contracts/events/webhook-processed.schema.json` | 1771 | `sha256:039fef99f5e98659ee3da79ac8f38fb37d484b955f9415d5a5850d174f04b3c2` |
| `packages/contracts/events/webhook-rejected.schema.json` | 1768 | `sha256:1363134d05fb377f314f8dcb10d00fb748477344a8b0cda4455a2dec3ed08c26` |
| `packages/contracts/jsonschema/README.md` | 300 | `sha256:7949d776d99bb869b182f44cf1ce4ee4cd83f604676b35b6b9e6327f42a6ee85` |
| `packages/contracts/jsonschema/account-connection.schema.json` | 4565 | `sha256:6f54dd205fedc1e1aef849e7f14a40964a785e71016f47d6be48f1121b05197c` |
| `packages/contracts/jsonschema/account-profile.schema.json` | 1375 | `sha256:91edf526f2e8fcb44c7014d7caad622ebaf4cbf1fa553ddbc8cba5084ed9ede5` |
| `packages/contracts/jsonschema/agent-definition-v2.schema.json` | 1526 | `sha256:add9cd6f1a086dd2da6c59734a9db70667f4a965d52449d338225c743fe23bd5` |
| `packages/contracts/jsonschema/agent-definition.schema.json` | 1169 | `sha256:fbe7c4a6a496fa8e09efafbdf3d81d35fd170dee07b4e43292be3f4f52b9c7f5` |
| `packages/contracts/jsonschema/agent-output.schema.json` | 1014 | `sha256:7abcb732813776b490921c8d66b8cf011da0b13f7e16e905832408a9befada77` |
| `packages/contracts/jsonschema/agent-run.schema.json` | 1228 | `sha256:b1841e0c17f966f68303437518dd75f622eb1a269dbb4fb719ee6d36b9fcb8a2` |
| `packages/contracts/jsonschema/agent.schema.json` | 476 | `sha256:a835c3150bf3f87079812cc9cabf9e8315090eb02d748a0fcc4b07214b1b306f` |
| `packages/contracts/jsonschema/analytics-event-catalog.schema.json` | 2908 | `sha256:03d95bd043f5b2ddbd9074c3239825cb015fa5db243f8babaace954d0730569f` |
| `packages/contracts/jsonschema/analytics-geo-quality-snapshot.schema.json` | 2730 | `sha256:404ac954ec813c271f259fdce47c5693a375b51b3410a033071847f2af8eae35` |
| `packages/contracts/jsonschema/analytics-kpi-snapshot.schema.json` | 4510 | `sha256:1d673493f25e7c921e06db3cebd8895df556f8b3bee2e36b103b40d72ac7b953` |
| `packages/contracts/jsonschema/analytics.schema.json` | 483 | `sha256:6b62c9421f6b2c4a03b5a83866b7032426556b45579a0b507957f59c603b82e1` |
| `packages/contracts/jsonschema/api-contract-baseline.schema.json` | 1680 | `sha256:52b3d5d1aa8204eef0a10c10959311ba5e78d2371e75730f7272eda24252cea2` |
| `packages/contracts/jsonschema/api-error.schema.json` | 1089 | `sha256:656744b8e771f4a48491b0ed8e540ba161a28a407356233cc1ce9098a73dfdd9` |
| `packages/contracts/jsonschema/approval-decision.schema.json` | 1394 | `sha256:5325fdf83bb437d3dc03df08a7ddcc332d209bf93af6cef2da6fbdb89f69a352` |
| `packages/contracts/jsonschema/approval.schema.json` | 4830 | `sha256:f89d6c7d4f78d2e52dafc8910fed648a9fd8aa719857cc8db4ceb6322116154c` |
| `packages/contracts/jsonschema/approved-model-provider.schema.json` | 1868 | `sha256:30cf33d1d012d4706b20cafddbb9cda7fede9f33581fa17276b0d7ec84de5b46` |
| `packages/contracts/jsonschema/architecture-guard.schema.json` | 1410 | `sha256:6b4a9e26525702713140b5909272bb5220b39279cf75127450bba3a0107e3f78` |
| `packages/contracts/jsonschema/asset-version.schema.json` | 3157 | `sha256:f0ca9fb8c8e27caa4eac30cc0d9058c0958a9cd07a65c5c34fef8671a5655a29` |
| `packages/contracts/jsonschema/asset.schema.json` | 963 | `sha256:acfd8ddb339180c5818500e0b16088f5c32358723adee3ba5c12af888f4fc55a` |
| `packages/contracts/jsonschema/audit-log.schema.json` | 1998 | `sha256:e97013bdca7d1e78f01fcacfb810983d6d74b807e3cf61121cfba6a0b468f25d` |
| `packages/contracts/jsonschema/audit.schema.json` | 399 | `sha256:ef1fa1029a3006a887c08c56b41064a09358a2d138de436642f0e986e2833cd3` |
| `packages/contracts/jsonschema/authorization-evidence.schema.json` | 1985 | `sha256:1ca1bf3b5586831f947068260e14a6af25cb9608e523bf135a4299646852b87a` |
| `packages/contracts/jsonschema/branch-protection.schema.json` | 1973 | `sha256:90db8ff79be47ac2f225d3cb89a6a7347304ff17432ec1e998ad65e5a14320a2` |
| `packages/contracts/jsonschema/browser-capability-report.schema.json` | 7555 | `sha256:9688ff5203f321685aad9b94f9f76f2c44687eaf16f7d0eb3fe24b4b29b2d474` |
| `packages/contracts/jsonschema/browser-recovery.schema.json` | 1613 | `sha256:56cff0ba2f009ea082b929e4c6d889198e192458d8b57d48162a5577b76b9e47` |
| `packages/contracts/jsonschema/browser-visibility-check.schema.json` | 2180 | `sha256:b3c11b21609238ccf9042ddca28c1353f075b575907f13b8018ec86d6ba94dff` |
| `packages/contracts/jsonschema/canonical-content-version.schema.json` | 8848 | `sha256:088e1a3f2ee5fbb93c6087e4be4d275ae3c37167b140092322e825bd293d6f6b` |
| `packages/contracts/jsonschema/canonical-content.schema.json` | 1393 | `sha256:5344cf92be3bcf5ac67d6da86eac33536ac4d3343b797939406c67846bfe681f` |
| `packages/contracts/jsonschema/canonical_content.schema.json` | 391 | `sha256:01d70c39688a22c8a214d7f6a341747efbb9b5761b8c22ffd22fbc659865ae48` |
| `packages/contracts/jsonschema/claim.schema.json` | 3620 | `sha256:4fbe27e7e4f06b01d752d3e8d047d3b6d4a7d09eaf76e2f748a951036d0c55d2` |
| `packages/contracts/jsonschema/console-auth.schema.json` | 1364 | `sha256:52178081bd79f4e3ebdf5ff4a377edd3d9463f5b460a18734ba78c01c7a6c5ed` |
| `packages/contracts/jsonschema/content-contribution-record.schema.json` | 2374 | `sha256:a97219964dd316b9632aa9876c55e19965ed36d5f3494f1cab866b581c339555` |
| `packages/contracts/jsonschema/content-editorial-series.schema.json` | 3410 | `sha256:a49d05614049feb5830c4bea92f619a9ee2b2d3ef2c9812296748a9ece6f951b` |
| `packages/contracts/jsonschema/content-source-collection.schema.json` | 5183 | `sha256:0e3d6f3af57a9ac9f39c1d1151c5591a6694fd41e689b8da243663683648f219` |
| `packages/contracts/jsonschema/content-source-library.schema.json` | 4388 | `sha256:1056f18667b9bdf4d2aeb3471eecd836d79db6ff70417d6f9b527e2c1014db9a` |
| `packages/contracts/jsonschema/content-variant.schema.json` | 1267 | `sha256:5203ccf8d22b5cdf32d656e7dc07670a904ffab6a951a7340c87fff274679c91` |
| `packages/contracts/jsonschema/correlation-context.schema.json` | 804 | `sha256:f3b662b85bc815bdb9b80ef5e75612900738724068b3aaf10d65828d86bc8c21` |
| `packages/contracts/jsonschema/cost-record.schema.json` | 1586 | `sha256:ad4f9a3feee274bb00f1fee8c5e23e23b965d60b4e19d367333f3cd8f5002756` |
| `packages/contracts/jsonschema/cross-locale-fact-review-output.schema.json` | 2032 | `sha256:c32f4872d8f96ecc08340ed27393cc35065e6869e1a70a463f053f57076aea2b` |
| `packages/contracts/jsonschema/data-processing-policy.schema.json` | 4073 | `sha256:729c8bd9f859b58dd483c4d04c58c90f78747d26f9ebe6797d7eb1beeba9c125` |
| `packages/contracts/jsonschema/database-config.schema.json` | 1907 | `sha256:783e981b2117aa68f59bf00d9040e5a0c698059c725b269e2620b99b4f0778e0` |
| `packages/contracts/jsonschema/deletion-request.schema.json` | 1338 | `sha256:6567aefb18eff56533ab8c7efb0d8e3e52c704111edeab9e39f6aedf1e41990b` |
| `packages/contracts/jsonschema/delivery-attempt.schema.json` | 6141 | `sha256:5208a762f780b62317094db6cd500b00cd52180fea6efe1fd43b9eb947e315ed` |
| `packages/contracts/jsonschema/delivery-mode.schema.json` | 266 | `sha256:13391ff21ededf528d08531c72acf691134c6a1f8dc3bd7e1e3a124389fa5b3e` |
| `packages/contracts/jsonschema/distribution-target-version.schema.json` | 7802 | `sha256:c88c5b3a96d137d694626fe3f44e68203bc9c66301c3b507292d02c114a5f8b9` |
| `packages/contracts/jsonschema/distribution-target.schema.json` | 1636 | `sha256:0b4a4af419e61e2996bc2e0ef0f62dda0e096584b6ab7b4cf106dc11cb6e9d7c` |
| `packages/contracts/jsonschema/distribution.schema.json` | 634 | `sha256:0bcc4d9bf0518b59024adf52626b9f13cc8eb86c48f9a39787edd6944190f2e3` |
| `packages/contracts/jsonschema/distribution_account.schema.json` | 460 | `sha256:e0db118b2f996c252e091dd3409a05a9bbd864b66dc851497a77344cea7323cf` |
| `packages/contracts/jsonschema/distribution_oauth.schema.json` | 392 | `sha256:f08baf97f27b30cb1e21d8e84896a9e9d4858b43795862232585e841a1127a6b` |
| `packages/contracts/jsonschema/entity.schema.json` | 1575 | `sha256:d54e622afe4b85693510419771c160a7bd6733cee348f0362f1e64157c2acf66` |
| `packages/contracts/jsonschema/eval-run.schema.json` | 3570 | `sha256:2429f39e153fc23207c36cbf684516e3b56d7a81bea4b5edd8fd0fce895a67e9` |
| `packages/contracts/jsonschema/evaluation.schema.json` | 491 | `sha256:8492ab7e2992711e606ee4ecfe37bdb581a5766daa28ff751438e3882fb8419f` |
| `packages/contracts/jsonschema/event-compatibility-baseline.schema.json` | 757 | `sha256:8e2a18e4bac50e50a3d514965a5ed6bcff9287471d785b26461656027d60f59e` |
| `packages/contracts/jsonschema/event-envelope.schema.json` | 1984 | `sha256:f5c58e868c857b2524828a19ab80586787f0ad9bd760f6711ee2fc3a6133e7ec` |
| `packages/contracts/jsonschema/evidence.schema.json` | 3792 | `sha256:71bb7ab2f2985e524b9dde8f14b550cde9eacf23b065953b93cef5ffe1438fb7` |
| `packages/contracts/jsonschema/experiment-workspace.schema.json` | 5227 | `sha256:28c3f1a95ae690b1b54392f0a023dac9544e4a82475178faee3e4426201e3350` |
| `packages/contracts/jsonschema/export-package.schema.json` | 1746 | `sha256:ce1d661126ecdfb1d1efcbd6a70b265635d0d5ab3b0e4e4202b17746ecbc8c84` |
| `packages/contracts/jsonschema/feature-flag.schema.json` | 749 | `sha256:60909f4e0ee5a4a8b6c320553e9e7720581d06d9346fd0829ec503d8f0c598df` |
| `packages/contracts/jsonschema/feedback-action.schema.json` | 2813 | `sha256:1012b7c9cd77a85daf4e7c1a68c9e92d60b5ccea3da3dd02f11444f5e310f10d` |
| `packages/contracts/jsonschema/feedback-experiment.schema.json` | 1964 | `sha256:7fb84ad70eced58046db0bc5517a7be6b0c8e890e891bdefc3bc8e0b17348edf` |
| `packages/contracts/jsonschema/feedback-item.schema.json` | 2835 | `sha256:cfa689fbca48a31325d51d01abc9082fa54914ac733de857eb07771640f9540c` |
| `packages/contracts/jsonschema/feedback-recommendation.schema.json` | 1341 | `sha256:bf6f106de18b7201a03469ca956e718973194538ecdc0f415c3f3501f41fb480` |
| `packages/contracts/jsonschema/feedback-scoring-version.schema.json` | 771 | `sha256:0532e4742382b4407ff33326c6b2028c3223007a1df0675de15f08e63f64236b` |
| `packages/contracts/jsonschema/feedback.schema.json` | 408 | `sha256:80852dc46f30a224fc07ac4dcf24e51ec547aed156060be6cfc6e1d2135353b4` |
| `packages/contracts/jsonschema/foundation.schema.json` | 1308 | `sha256:d104684803157b16626bb02d65c1eb00066e6cd4d619d4a621c4e89f4083ba32` |
| `packages/contracts/jsonschema/geo-content-assessment.schema.json` | 4786 | `sha256:9939a0181489c716ce4b32a5702b1fb39ff4a44c8eca967236c37dbe1268bcb7` |
| `packages/contracts/jsonschema/geo-query-fixture.schema.json` | 3206 | `sha256:b083ad40bd89b97d6a9d54fc9e9f94e1084ebb883fde6bf2034c68964b4286bd` |
| `packages/contracts/jsonschema/geo-run.schema.json` | 2593 | `sha256:cf89c82df13072a8b910ca886134a5213cdb391766e8251264329b9d66d1078f` |
| `packages/contracts/jsonschema/geo_content.schema.json` | 424 | `sha256:bae34b8b085ffda4c3e127e529ae0581134b06698225c5870cb9f94a1eb740d2` |
| `packages/contracts/jsonschema/geo_region.schema.json` | 364 | `sha256:ba4f944d87ea88b8a13cd91544cc5a707374579a32826de456e8b7c78f032045` |
| `packages/contracts/jsonschema/golden-set-version.schema.json` | 1613 | `sha256:a4a59e8d37e2225f926fc4af995c8f4c2325a8a69186e199920b2b37d06f109b` |
| `packages/contracts/jsonschema/governance.schema.json` | 849 | `sha256:68140d9b15974e6f59be37c91c692a9b25b19cec5e508c20837b937599a1683e` |
| `packages/contracts/jsonschema/graph-attempt.schema.json` | 866 | `sha256:fea52259abeb3881ac1c25bbae21954a6a1b9f3c47f7f042111c633431c60134` |
| `packages/contracts/jsonschema/graph-definition.schema.json` | 793 | `sha256:3fa6563a51bcfcdc07f906429a0a8dae0e2973106f38be1b08ea5a420f388e49` |
| `packages/contracts/jsonschema/graph-state.schema.json` | 2050 | `sha256:9ae3e669bfd81a020aa02579537c474afb292d7b0c22a599a2644f8c6e8bb607` |
| `packages/contracts/jsonschema/human-interrupt.schema.json` | 1017 | `sha256:6b31b9c350ccd942a8338800625432c724c70fd0ce1f20e89ddd6dd699bbf6e8` |
| `packages/contracts/jsonschema/human-task.schema.json` | 3770 | `sha256:c99b8eac48d011667683bc1d7e0e5913ff7b62845a4c8cd08e10a16dc80f59ef` |
| `packages/contracts/jsonschema/iam.schema.json` | 470 | `sha256:388813b90f3b3b641f0ed6da65fedf765a901b09d7673e5dddeec6002088cb37` |
| `packages/contracts/jsonschema/internal-iam.schema.json` | 1204 | `sha256:12a0000b6a46467e39487ce936464deaf0e40916d3f4a38176a3323746f1371f` |
| `packages/contracts/jsonschema/kill-switch.schema.json` | 2710 | `sha256:2603526b97c68606bdd272c470ddb36c75a363ae0682bff217870ef7d709a59d` |
| `packages/contracts/jsonschema/knowledge-core-version.schema.json` | 2610 | `sha256:2d4a21f32634e915cba4f9d9909e0455861df076f4291c026eb9c0ff1b16eddd` |
| `packages/contracts/jsonschema/knowledge-core.schema.json` | 1472 | `sha256:8d74e56abc587f8948f087957500452b8df7e29d9d7f6d7fe21995f776718cd4` |
| `packages/contracts/jsonschema/knowledge.schema.json` | 521 | `sha256:90e8e410cb6357f719f2f89bfa0074241fd52c9a6fce34f6f3c2b7d9e174fb05` |
| `packages/contracts/jsonschema/knowledge_site.schema.json` | 310 | `sha256:0f6f9a81a850b281abb7c146ee7c5aedc8ee16c332697d8abe88c3e136e4ee28` |
| `packages/contracts/jsonschema/lineage-query.schema.json` | 1194 | `sha256:7b0e6f8f4d2d9912cb0bb45b00a7aca8cda62f36205f36a72aae3b5f83b6d308` |
| `packages/contracts/jsonschema/media-asset-lineage.schema.json` | 1860 | `sha256:e292e72909185291fa6a90471ff74f473e77461d76d1b1500aff58557bebb9d9` |
| `packages/contracts/jsonschema/media-output-spec-version.schema.json` | 4130 | `sha256:23bc67f5951d6dbe17cbf7a2376effe79ea57e107289beb9cf8b14a8e9d1e7a2` |
| `packages/contracts/jsonschema/media-output-spec.schema.json` | 1487 | `sha256:1cc97423fa34c730d348f0b8bdc3c3b4121298675d26f023bc4f303654de5e4e` |
| `packages/contracts/jsonschema/media-script-version.schema.json` | 5053 | `sha256:4bfd1cd22c10e609c637c196fdf986950fbf3f64f3d4bd28fdf348294052bf4e` |
| `packages/contracts/jsonschema/media-script.schema.json` | 1159 | `sha256:547b2d046da55e242e5eda50424d5f2eaaec653ffaf680d14b08a37cc893fc1d` |
| `packages/contracts/jsonschema/media-storyboard-version.schema.json` | 4571 | `sha256:35897fc994f061e9e6b6e4be24686cceeee230f06f67b5414e7da0d8bd726020` |
| `packages/contracts/jsonschema/media-storyboard.schema.json` | 1056 | `sha256:ced2e2d08027a5a82fa04dbbc8da802d3bf526bdceeb99bcfab9ffc5d528d971` |
| `packages/contracts/jsonschema/media-subtitle-version.schema.json` | 5044 | `sha256:255f26a95d59b96497f753a9713e109a392b2440c34c4eca55ba7f329abc80e1` |
| `packages/contracts/jsonschema/media-subtitle.schema.json` | 1200 | `sha256:08043e1ae8cce1d3b5f79d5c9984cf403e2052f74681ef0960622777954d7f75` |
| `packages/contracts/jsonschema/media-visual-asset-set-version.schema.json` | 4063 | `sha256:de790e3859f6d7c5a6f83c121854a381cd16cff4d4efb6528e36c2063fd8c530` |
| `packages/contracts/jsonschema/media-visual-asset-set.schema.json` | 1202 | `sha256:028dacdaaae481301d0383f5d276b6e9277c60051dabb38476889e70c89cf80a` |
| `packages/contracts/jsonschema/media.schema.json` | 331 | `sha256:33e68b4cf3d3edfaa078f3602ec32f922abf2fde5274511d138e45b2c79a0adf` |
| `packages/contracts/jsonschema/metric-definition.schema.json` | 3197 | `sha256:7749144aecfd4752b06b5d8744a74a8a2cd5cfc739da380e117e8b19b11cb47d` |
| `packages/contracts/jsonschema/metrics-baseline.schema.json` | 3285 | `sha256:9534093fa75e334c1771d1228a412716304833e6bcdb628371a3c8f22f2f8c41` |
| `packages/contracts/jsonschema/migration-baseline.schema.json` | 2137 | `sha256:d7ae95e988db63866ca1b6259172c120a6ce46dbf2c1142035d1f45305d9e67a` |
| `packages/contracts/jsonschema/model-budget-decision.schema.json` | 1334 | `sha256:e987bf685ac5416c6f387e2ddd485d8a94b9e676591894b40945ebd127cbee5b` |
| `packages/contracts/jsonschema/model-budget-policy.schema.json` | 1388 | `sha256:81ed8c9668f3b4a817f2321814274018161a9b1f342aab0fe53757f3d1a775a5` |
| `packages/contracts/jsonschema/model-call.schema.json` | 967 | `sha256:6fffe472001ada9e1a770a0fc40e2223c4546540b4972d46fe4291b7e1b01fdc` |
| `packages/contracts/jsonschema/model-gateway.schema.json` | 1106 | `sha256:4e9d7b88dd2efdf426de9e1090234c63fcd43c84c381ac968b3bd4f7067e3076` |
| `packages/contracts/jsonschema/model_gateway.schema.json` | 500 | `sha256:5f23fe1b62ae84b5dac4602ec248c528e7372942040602b87285bd37f680dc39` |
| `packages/contracts/jsonschema/node-execution.schema.json` | 1110 | `sha256:f805d7364adcdb4dd0e87e368013c19edcc61bbb4efcf0071706693a7ae20b6a` |
| `packages/contracts/jsonschema/oauth-authorization-session.schema.json` | 1333 | `sha256:12306785717a50ac6bf80af2702ab498111645d31a478aba12d3bf97e952b85d` |
| `packages/contracts/jsonschema/observation.schema.json` | 3902 | `sha256:8702f41c6f2935cb3188977676b8199ce88f42de1a76b8fa51fbf6cb083a96ba` |
| `packages/contracts/jsonschema/operational-targets.schema.json` | 6066 | `sha256:5014dca6dd7daafcb5575e0a379baceab4be7bae4bcfcc394997f6e2b40df455` |
| `packages/contracts/jsonschema/operations-safety.schema.json` | 1973 | `sha256:f8cb5f61ab4be84811713258b196db619b26e4a7ef86fcbdbb7a263012c42466` |
| `packages/contracts/jsonschema/operations.schema.json` | 355 | `sha256:a76447e5d835dc94d159a57473152683bf0365bc993ca02b66f865d809d3fd26` |
| `packages/contracts/jsonschema/outbox-event.schema.json` | 3534 | `sha256:b4617d8f93bbf5cb3b01139d22a4b68f7caa06133ea1fa210d61dad0efd841f6` |
| `packages/contracts/jsonschema/pilot-run.schema.json` | 1295 | `sha256:631713903f3f7fb9e7ec92e58e222bfa2831e470cc2f8c681afcad48f49de7fc` |
| `packages/contracts/jsonschema/planner-input.schema.json` | 772 | `sha256:6f2591181e6fa0c02d67128d433674d151e8c67fc01bebefae0ae9a1a408145a` |
| `packages/contracts/jsonschema/planner-output.schema.json` | 1850 | `sha256:c24718326fc284726aeb898bead988cfbd216429cf61d964121f3528e4895a1f` |
| `packages/contracts/jsonschema/platform.schema.json` | 1268 | `sha256:a576e8c8dd685fda2d69bfe821dbd76bffb78ffed0d0f958615f40cd4f95e0fd` |
| `packages/contracts/jsonschema/platform_adapter.schema.json` | 509 | `sha256:b30a273a6f5ae9589fdaf2412c2cc1968f5b5cfd0af92abdf692ed995fbdf7a5` |
| `packages/contracts/jsonschema/policy-card.schema.json` | 2642 | `sha256:fd7262ff1ac4a6c82d64d62dafa49a259ef94327e175c31607766756e0af9f15` |
| `packages/contracts/jsonschema/policy-decision.schema.json` | 2777 | `sha256:cbb073f1032feb931b93bacf833f11f622fa46eb6c7334180c327e29a4f6261b` |
| `packages/contracts/jsonschema/policy-snapshot.schema.json` | 4301 | `sha256:e713864f5f161bc7a3d878ded687a3bd9cff248450817e576a2944f306332995` |
| `packages/contracts/jsonschema/policy.schema.json` | 346 | `sha256:c40c0a4c2a5bf5edd479fbc94eed2d86dc445c1f3b76f9bd68a436b407091f06` |
| `packages/contracts/jsonschema/production.schema.json` | 358 | `sha256:a45373dae1e1a627fb797b3e0ba9cdcac05229efb02cd9c4fac6b4b325380f34` |
| `packages/contracts/jsonschema/prompt-template.schema.json` | 766 | `sha256:90c3e4aef21a2d1789c9ca482ba48532f3a9335eacd800b5aacbb73623d51a14` |
| `packages/contracts/jsonschema/prompt-version.schema.json` | 1394 | `sha256:10a3850a9d432dfbd95532a1e756fc1b89b01eef298eb589f00e91eb886340d2` |
| `packages/contracts/jsonschema/provenance.schema.json` | 477 | `sha256:1d9f3a168b5eb2944e6ab3004f7ca3e2c4fe947e29316067ca58b0487dcffeb8` |
| `packages/contracts/jsonschema/publication-intent.schema.json` | 4435 | `sha256:d3d45977c4d9d6f9a9e8399559445bb08fff557c321c67f8df2808cf5cc3ee16` |
| `packages/contracts/jsonschema/publication-record.schema.json` | 3522 | `sha256:7d0a04e85c50f7783656c983621fd40dd29be7153561497961a698e934618959` |
| `packages/contracts/jsonschema/publisher-capability.schema.json` | 1231 | `sha256:c2e5106997766955d76f8d36dd1e71ef8d463b175d13984117f2eec36fb252ea` |
| `packages/contracts/jsonschema/qa-agent-input.schema.json` | 1502 | `sha256:58f12ae8b6c8354326c2fd6557a0bccc2c15eaa32fc19c044dafe1852f3aaa64` |
| `packages/contracts/jsonschema/qa-agent-output.schema.json` | 2193 | `sha256:cf001f6bc17fb1e53a8e964177a3e6e5704661bcd94038716f5145b00e9adf46` |
| `packages/contracts/jsonschema/qa-report.schema.json` | 5205 | `sha256:f07eb0d88b92500a3c62c671325b3f15b492eac0da9c91e41fb5db76cb6c969f` |
| `packages/contracts/jsonschema/qa.schema.json` | 467 | `sha256:7e8e49f217fcc919436e3aa30fe4c9ced8140c8f0ea29402080facf17d888ba2` |
| `packages/contracts/jsonschema/raci-policy.schema.json` | 3279 | `sha256:294c9927ab20a3d62fe7cfd5a088d42ad001f67da54b13e6da19a872f3dc9212` |
| `packages/contracts/jsonschema/real-account-dependency.schema.json` | 3070 | `sha256:bfea325e61f66758003e863929ee4b3ad665485e6e485bf7132574af998393d1` |
| `packages/contracts/jsonschema/redis-config.schema.json` | 2380 | `sha256:2cdb8c1e65790159ca7b19bc48d32a049f1e58a4216811d5da742cdb4f47843b` |
| `packages/contracts/jsonschema/refresh-recommendation.schema.json` | 1244 | `sha256:ebd9956a5c74d048521e894c6474285345c77c197b51882bac1d57bdbd57a27e` |
| `packages/contracts/jsonschema/region-check-decision.schema.json` | 3760 | `sha256:6f571c6290d113d9ec7e689b910c08c3014b1518257b98e9663b5c11e930886d` |
| `packages/contracts/jsonschema/region-deletion-policy.schema.json` | 2947 | `sha256:979f0e3506f4f3d8b975dab266cf9e0c1c6fd6160446f0243a1104a0fe52e2fd` |
| `packages/contracts/jsonschema/region-profile-version.schema.json` | 4353 | `sha256:ede68909033c9753d8addfd795c77d90b1e07fd0ab9ac2704b4630357868281c` |
| `packages/contracts/jsonschema/region-profile.schema.json` | 1211 | `sha256:c3e1d650d79a93f03136b781fdc92115c5871f853d20eefff95667ea83a93665` |
| `packages/contracts/jsonschema/region-rule-decision.schema.json` | 2119 | `sha256:656152f746d893d3887befe5466d70f2835536193f508017c0621c768209429c` |
| `packages/contracts/jsonschema/regression-threshold-version.schema.json` | 1574 | `sha256:93ebbdd7bb3afe8d1c0d610cb9615507de74b0c1ba27246db768d3db08b7f377` |
| `packages/contracts/jsonschema/release-levels.schema.json` | 2009 | `sha256:6274cce78b1ca9bb14f09b5be6ae6a81a50536e90bffcb09ed5dc31dcb14c804` |
| `packages/contracts/jsonschema/render-job.schema.json` | 6933 | `sha256:a43f3640413e42dfa3d59332aa6a1b999363745432b01609af24fa9d87c19077` |
| `packages/contracts/jsonschema/render-retry.schema.json` | 4061 | `sha256:1b921ab4cb0ff21dc8b5b8b8b60c8e6ced9e182c4a583e562c5dadac6bf61371` |
| `packages/contracts/jsonschema/research-input.schema.json` | 1494 | `sha256:4430108f1579a6254ed2a2cb653f160a606be32cf121fb9b4a3eff7e7b9fc2a0` |
| `packages/contracts/jsonschema/research-output.schema.json` | 2531 | `sha256:b1129b973c23b6047b745809fc4f9676ef6c84a31a7e44d2196ec205947f6f32` |
| `packages/contracts/jsonschema/retrieval-result.schema.json` | 792 | `sha256:fd7b96422025862be033005fb5302b14a2c2b08c220208fc410716b66e2b4256` |
| `packages/contracts/jsonschema/rights-provenance-input.schema.json` | 3242 | `sha256:41aeafbb4ea7703db9d126ee14114f1641a54afe0e86d19b65bc1c188b18087e` |
| `packages/contracts/jsonschema/rights-provenance-output.schema.json` | 3245 | `sha256:9dcf0b4c049af463b48222e19c83d9a0e25808f4039f050a2f6787a2a234622a` |
| `packages/contracts/jsonschema/rights-record-version.schema.json` | 4154 | `sha256:7f4d7ee59881f1d61bdab46642611cd7c24716acc4b6d8befedfe3530423f9c7` |
| `packages/contracts/jsonschema/rights-record.schema.json` | 1209 | `sha256:194d510dbaa2cd2134890252312690ae86b729fb66a7f4c2eff7c8d5af36fe25` |
| `packages/contracts/jsonschema/risk-policy.schema.json` | 5320 | `sha256:449c66aa0aacaca1384a7a36868eb902c28b8998749d8112c099b3a82767628e` |
| `packages/contracts/jsonschema/runtime-entry.schema.json` | 2241 | `sha256:5634bc0d7f86e3274b077f8697c6645577af5ee8bbc4e030fa1e673eec89eb14` |
| `packages/contracts/jsonschema/sandbox-run.schema.json` | 2271 | `sha256:6658a1d71606050013bb2cd70c5d2cbda7c900f45c16701bd9113ed387c71ebb` |
| `packages/contracts/jsonschema/scheduler-job.schema.json` | 926 | `sha256:67bbda290f7640b9b8a500d77d28caca8e66727e521c7cab3949cf502dec93cd` |
| `packages/contracts/jsonschema/scheduler.schema.json` | 488 | `sha256:a40911830d80e465147fd124a53f75440637b22253deeb488d2b3a9bf9c242a4` |
| `packages/contracts/jsonschema/site-page-version.schema.json` | 3809 | `sha256:963a269ba29b1a22151cccc69d12c9245779a01468d4ad5b786a09cb080bacb5` |
| `packages/contracts/jsonschema/site-publication.schema.json` | 3028 | `sha256:d04946d167c4491f144a4430f84b703050a4387f4caba84b77de73fec09594d9` |
| `packages/contracts/jsonschema/site-quality-report.schema.json` | 5032 | `sha256:9f2930a2e6f1cfc52f845fe72e6089cc40c9395eb5daf5255bb002b5fca06704` |
| `packages/contracts/jsonschema/site-structured-data.schema.json` | 5594 | `sha256:81f9808a1ded87133270efb6c6a151a98388b8ad518e79d5f63ed691a3ac8617` |
| `packages/contracts/jsonschema/source-snapshot.schema.json` | 1591 | `sha256:fc906d98e78c5b2757725f6c5935dd6f7676b327eebb7c391be4dca501bd0635` |
| `packages/contracts/jsonschema/source.schema.json` | 1712 | `sha256:15d86a0583bc3d4ae28c5734d3a2607e76a3417195fd4a396c1474532a0e0872` |
| `packages/contracts/jsonschema/storage-config.schema.json` | 2050 | `sha256:2591190cd176d12e0d8efe145d20ded7e5c9011f01ccd80e39da4d31bbd3bd4b` |
| `packages/contracts/jsonschema/storage-object.schema.json` | 1387 | `sha256:448560a7fcf3c66293a427f4f1870be1741919741267b9cf5821040182ba2343` |
| `packages/contracts/jsonschema/structured-log.schema.json` | 1410 | `sha256:e5f6e4fa9421ede4bec3f394b634cb54c570af2b99e3c46ca1ce3e1ba33a7811` |
| `packages/contracts/jsonschema/supply-chain.schema.json` | 867 | `sha256:f3429f358db21e88746fc56148073fc83319e9d0b294f9b1bae6660de09e41c4` |
| `packages/contracts/jsonschema/support-message.schema.json` | 1183 | `sha256:74fbccb0b71b47ca699c0a664810a3ad80903aecc959aae29acc91eb3ba40687` |
| `packages/contracts/jsonschema/support-thread.schema.json` | 1702 | `sha256:05d53fb416b98f5d0921f832c353f8adb7f950203968146cf18f37f97a87b8de` |
| `packages/contracts/jsonschema/support.schema.json` | 482 | `sha256:502b818d7f7271663ddf1df469a5b74301c18777d4e9f207f8f27095e7bd558a` |
| `packages/contracts/jsonschema/synthetic-fixture.schema.json` | 2889 | `sha256:794e5383af290276131dd4070e7a9b62cf36eca71e0eafbfc335c87eba4b0a31` |
| `packages/contracts/jsonschema/task-failure.schema.json` | 1402 | `sha256:114644a26efefd9baa77887fb657e9859b7a3e88504838ead21cecda6731a113` |
| `packages/contracts/jsonschema/task-job.schema.json` | 3420 | `sha256:2170c5b3eeb23ba90648f48a136015c5e0bd5ea7069cb39b53b6e7d7477d8612` |
| `packages/contracts/jsonschema/task-queue-config.schema.json` | 2783 | `sha256:6820de67dd952adb3f6a48c3fc566735c5b957a6e7d5a9a05b43fe9c01ae8410` |
| `packages/contracts/jsonschema/tech-stack-baseline.schema.json` | 2557 | `sha256:153bf9abf141520bf95eaa8073068d6b501bc143c16911a34bb4a773574d48dd` |
| `packages/contracts/jsonschema/terminology-version.schema.json` | 1232 | `sha256:5595b369de02e2a92f93dfeeb7795f4ebaa6fb81c193bb54f620de5903969699` |
| `packages/contracts/jsonschema/token-lease.schema.json` | 1148 | `redacted:credential-name-marker; metadata-only` |
| `packages/contracts/jsonschema/tool-definition.schema.json` | 747 | `sha256:f36a1d771aba78f278d6b94c9a4edca6ab3037acf3a1d648f7ea793849203c41` |
| `packages/contracts/jsonschema/topic-brief.schema.json` | 5965 | `sha256:2d2c7026f5d317dc26a00967e2a1fb054a751f8414609088fc9f4158e3f4ffd5` |
| `packages/contracts/jsonschema/topic-evaluation.schema.json` | 2237 | `sha256:13c50a9fb8a9477794b660a67ed37de43e105e21e63e3082cc68b1557fc217ae` |
| `packages/contracts/jsonschema/topic-grounding.schema.json` | 1036 | `sha256:4ade3a0ebf8c7c5d58c9f0c14f1eadb5aca458dbbe8067f20c92b0365f688663` |
| `packages/contracts/jsonschema/topic-opportunity.schema.json` | 3573 | `sha256:d92211efd20d4fae69f8c4d6094edc362d61f72f3f9f179db5491920483c089e` |
| `packages/contracts/jsonschema/topic-pool.schema.json` | 4666 | `sha256:28d399268c9d3c2caf288dd3738e465731b9b2feb305d3f2bfe6720d7ccd2239` |
| `packages/contracts/jsonschema/topic-score-snapshot.schema.json` | 1782 | `sha256:53162c4a94eaf1839c3b7cd70fc8cc2448f5468697c8cdb5d5b169ff04f453cb` |
| `packages/contracts/jsonschema/topic-signal-import-row.schema.json` | 1444 | `sha256:8c36332c4fc373166166ec1ba77cb78e5ff4c55e4b2e2f1a3f26b0ad968fb026` |
| `packages/contracts/jsonschema/topic-signal.schema.json` | 2679 | `sha256:e02b5b78209794dbb5eee5d4be1ac10f9d7c510df1ece6e373561865768fe8f6` |
| `packages/contracts/jsonschema/topic-taxonomy.schema.json` | 1363 | `sha256:08580c5cb8db2bbe6e6424656921705126ac46938c9513232487fd5d11ff0e43` |
| `packages/contracts/jsonschema/topic.schema.json` | 467 | `sha256:5af98f239b70408d3be087a0f82648aa961cd99f1806e76fb68ec0455ca4c311` |
| `packages/contracts/jsonschema/tracing-cost-baseline.schema.json` | 3213 | `sha256:2928f4aa426cb05ffaddb23313f6e700b0b249e8724e6e9b41bd0afa2131f897` |
| `packages/contracts/jsonschema/transform-input.schema.json` | 3168 | `sha256:9f4c1b07daa41007e43898da9f3ac2d6f34cdb32d7b3249f760df30eae29dd83` |
| `packages/contracts/jsonschema/transform-output.schema.json` | 2112 | `sha256:62a2be33bb25672e41880587802bebbce8d6d0e11bf3e884d6ebce2dc4ba7d62` |
| `packages/contracts/jsonschema/translation-memory-entry.schema.json` | 881 | `sha256:8a872fedbda7f698642955fcf01569c1c83b7c2e72dfffc711cfc979b64116f1` |
| `packages/contracts/jsonschema/variant-draft.schema.json` | 2232 | `sha256:589332f5ab5549b713a7f85bce7ff445570c20b8fd1899630cb58e2dfd8d75df` |
| `packages/contracts/jsonschema/variant-version.schema.json` | 4257 | `sha256:62e49a74b0b1846b525d021e6c3fe74d36f55226c341ebc5835c936895dfe77a` |
| `packages/contracts/jsonschema/vendor-inventory.schema.json` | 2967 | `sha256:795fb21ada2166dd2ed43916d57df3dc9910df32711ce44d72adc52ab5416593` |
| `packages/contracts/jsonschema/vertical-scope.schema.json` | 1963 | `sha256:55385d1be27e91eba0e34f2ab1f2ba5d5c7d09d17432d1078b12de50eb886dbc` |
| `packages/contracts/jsonschema/webhook-receipt.schema.json` | 2234 | `sha256:a1861ab5b5f625594a6939803c381b2f49419e6604ff05f3d726e00de6d27cdf` |
| `packages/contracts/jsonschema/workflow-business-backup.schema.json` | 2083 | `sha256:710e64397749e976919bf6d9393521fdfdb975b8d4a6537c0909006928ff12e5` |
| `packages/contracts/jsonschema/workflow-run.schema.json` | 1101 | `sha256:16cb65b12a3a924b4a890211ca8323dbd2a5775fc49671f5653c448f25ca6369` |
| `packages/contracts/jsonschema/workflow-runtime.schema.json` | 1520 | `sha256:52160280705b93be92831d59a6c68b57587a50dec246e98a745d0f3645401a5e` |
| `packages/contracts/jsonschema/workflow-step.schema.json` | 1184 | `sha256:7c583154b7dc781b51c1768d37616b7af75862df3052a08de271d483a49c28b6` |
| `packages/contracts/jsonschema/workflow.schema.json` | 340 | `sha256:86a58389ce2a177fbeb471803c6b45a0d174c8ad64162dd263cfd607ada7eacf` |
| `packages/contracts/knowledge_errors.py` | 305 | `sha256:496ea532939e5d6bb4bdf42d428f3a28ceede363bb6ddfb9b77cc4524799c382` |
| `packages/contracts/model_calls.py` | 293 | `sha256:02ebfac6b1b5091cc47d7222f14f5db7ca44268df4269b6c190782ebf0bf816d` |
| `packages/contracts/openapi/openapi.yaml` | 27813 | `sha256:d7ebd148d25f1d1efa87811383bf99f46055e06797f09f486bdbaa8cbc3e988e` |
| `packages/contracts/placeholder_svg.py` | 1501 | `sha256:3caaefa9eb6609ed5dc2d1f1f7ac4762da2c8c91385d4819d882765c83ac5ecd` |
| `packages/contracts/rights_errors.py` | 323 | `sha256:a556da829f2289dc51be265d8c66441b64898719e1bcea99817f73b224ca8186` |
| `packages/contracts/source_errors.py` | 242 | `sha256:8e9370acb0cf569b2f163ea8442534a20cbd1ecd89e8cd2f366aed124bf8d9ba` |
| `packages/contracts/source_json.py` | 453 | `sha256:047891e905a04516380ef0ce99bf68b6571ce5f3e685e66d036cd31551805804` |
| `packages/contracts/source_library_errors.py` | 218 | `sha256:646f5ac7e1acc3a81483fe5eec5a405fb59064990d491d8115b03742d12ace2d` |
| `packages/contracts/source_rights_errors.py` | 310 | `sha256:914ece5bf20087b328cd934021dc9e1cf04826c29331578c448ade8b396a274d` |
| `packages/contracts/workspace_identity.py` | 180 | `sha256:abad462927a4142ace2ab10a7da7df0cba6aad32855b7a24bcda27395b48ca42` |
| `packages/contracts/workspace_persistence.py` | 3011 | `sha256:e2c8fedd7c270ac6b1171cda9b7a76021e6305feb4f7f39d0cd819b2ef6669d2` |
| `packages/db/migrations/__init__.py` | 76 | `sha256:46fedfd64d5dac6ee50d93dd4fe1edf273e3220963309dd87f66c02488bc126c` |
| `packages/db/migrations/env.py` | 2499 | `sha256:2ae8c6fedd6a07659d625895be6a16f61025b08c3f10599368ce01119aac3178` |
| `packages/db/migrations/planned/README.md` | 225 | `sha256:027df97c76cdee9fa42a850cb6df86f58a12d79fb169b7ecdf0599dcf5bbb4db` |
| `packages/db/migrations/script.py.mako` | 476 | `sha256:df840a71446cb20ef3fecc9664b44722913cf40af55719ed70123baeece453a3` |
| `packages/db/migrations/versions/20260915_gov_001_governance_scope.sql` | 963 | `sha256:21541f7d274c45d0108a2cd3073c5df99f5d66f21a8173c6ea25d295b83767cf` |
| `packages/db/migrations/versions/20260915_gov_002_release_levels.sql` | 448 | `sha256:ba9ff526a5c45d50a30645c6495ab3ae5634f7fc6b560e839010b6d6e2261932` |
| `packages/db/migrations/versions/20260915_gov_003_raci_policy.sql` | 570 | `sha256:c1753f7b9c71d7941830fa6ebc66362d473361371494e1375297ae8f5f2c54a6` |
| `packages/db/migrations/versions/20260915_gov_004_risk_policy.sql` | 590 | `sha256:87531de51a1c04b169766bc1d9d688d2a775158de7b4dcfaa25d12641599a5be` |
| `packages/db/migrations/versions/20260915_gov_005_policy_card.sql` | 1390 | `sha256:173a83ec704507fb4bd8b97af1e85d9566ad7f8a6ba5322ee54ae386b718253e` |
| `packages/db/migrations/versions/20260915_gov_006_tech_stack_baseline.sql` | 606 | `sha256:5c55d57103e2b31113d675109b21758150112ef7eec1d2a09d6e17267dc6683e` |
| `packages/db/migrations/versions/20260916_found_000_repository_inventory.sql` | 748 | `sha256:8bf6bc905eb40bb5d8c2f8b8ee3cf0acd7f3b421c14cda9b8a8071ae379ef24e` |
| `packages/db/migrations/versions/20260916_found_001_repository_baseline.sql` | 821 | `sha256:0be3c69bf221e9d5db72c051c297233531fc7e1601b0d1065158b8abade5d601` |
| `packages/db/migrations/versions/20260916_found_002_runtime_entry_baseline.sql` | 652 | `sha256:5a24158771e0f5231e392fcad86eed83570286f849aeadeec09fed70fd87ff5d` |
| `packages/db/migrations/versions/20260916_found_003a_database_baseline.sql` | 869 | `sha256:b0e157ec8c635b7f1c59011ee6455c1d4b84a9111c07d4c3d4ae38ae744d90dd` |
| `packages/db/migrations/versions/20260916_found_003b_storage_baseline.sql` | 1603 | `sha256:74e67c4f5476438663c725d3f1da7d940c6af23d397cc7820859cfb055e60c3d` |
| `packages/db/migrations/versions/20260916_found_003d_task_jobs.sql` | 1619 | `sha256:0ad6015ea6126c9ab7e1efe172c679c17f6d113e7e1315af8216659755d86892` |
| `packages/db/migrations/versions/20260916_found_004a_migration_baseline.py` | 2606 | `sha256:3088efaea0e90d27a62027af0d3233149f96deae1828c3d84e5434bb3d14aa59` |
| `packages/db/migrations/versions/20260916_found_004b_outbox.py` | 4077 | `sha256:4aace5655e5f3b2af60e6a45006435d863ad02ca2c4ba11eaf46754c39322d92` |
| `packages/db/migrations/versions/20260916_found_004c_task_leases.py` | 1636 | `sha256:90d711b1ff9f53ed2cf7b7e20081931238094c65280d0498dee66356f0a15d15` |
| `packages/db/migrations/versions/20260916_found_004d_failure_retry.py` | 4103 | `sha256:77ac77c9ff4b9b7c3edfaca4272952835da3741ea4fe62a5a5a64dd07379b1d3` |
| `packages/db/migrations/versions/20260916_found_004e_replay.py` | 409 | `sha256:2b55e411df41772b8bfb165eb4112dca9db0b9700cb2884c79ed7da20e568085` |
| `packages/db/migrations/versions/20260916_found_004f_api_observability.py` | 508 | `sha256:f9ddd7234e7440c8f8b5d6abc611ebe91972e61194aa55ca0f151ac414aa4017` |
| `packages/db/migrations/versions/20260916_found_006a_health_metrics.py` | 442 | `sha256:5159eac629b9d41ea6a2454d72edbee731a3e49aa8d2027dea799f6c968e3243` |
| `packages/db/migrations/versions/20260916_found_006b_tracing_cost.py` | 442 | `sha256:96b5313ded9748a63514e9ea5da2afb73be9a69ec51f16e8be2e959d22b4749f` |
| `packages/db/migrations/versions/20260916_found_007a_openapi.py` | 295 | `sha256:a3e9c8b8a82eb3fe3e4b97569bd0e2a6aaf1484ea3412ad50c31a90d865eb9af` |
| `packages/db/migrations/versions/20260916_found_007b_events.py` | 285 | `sha256:5d4a242d5b7d76cab2c68fcdb247e072a2e9fd598cfec4326f751ab02cc804cc` |
| `packages/db/migrations/versions/20260916_found_007c_agent_output.py` | 258 | `sha256:df611e2552beb7ac8c8d257cf80b622424ae640e9f6d755254171f9e55a27f21` |
| `packages/db/migrations/versions/20260916_found_007d_core_contracts.py` | 340 | `sha256:899bb5ae439c17de966e667ee2a9787081b3eefb8156026d7f319d81fc0b8b95` |
| `packages/db/migrations/versions/20260918_account_core_001.py` | 374 | `sha256:5a108b95a978d855cbcbefb7ba99421ff030c4e4104e303823d942020225c740` |
| `packages/db/migrations/versions/20260918_agent_core_001.py` | 378 | `sha256:8401e38423addc327f0907c65467656d1fa21b41a9dbf251727bca861bac629a` |
| `packages/db/migrations/versions/20260918_agent_core_002.py` | 378 | `sha256:3a84579c312ea999739b1bcaa664cb96209c54e128c9f433ee7520eed849eef2` |
| `packages/db/migrations/versions/20260918_agent_core_003.py` | 370 | `sha256:0b5e834c3341a4a6719a2771cd5b6a2a35e2554d06d85ab82a272b126d6ffed9` |
| `packages/db/migrations/versions/20260918_agent_core_004.py` | 381 | `sha256:3a1510db5e55ebc726552cf34de564a4cdb411ab1150981b3585121478df581c` |
| `packages/db/migrations/versions/20260918_canon_001.py` | 9828 | `sha256:e3822403cd1a4ad2b928b16289866a64905b6412f77486388742081df923b7e9` |
| `packages/db/migrations/versions/20260918_canon_002.py` | 3311 | `sha256:fcb1c73648a1bbee3af43a4ffa506659054993fe40e0227031371917104a9707` |
| `packages/db/migrations/versions/20260918_canon_003.py` | 1126 | `sha256:ad1edec8564aafbda66655fd5fe40b1aeb85333c07432b907d8afcd18d762855` |
| `packages/db/migrations/versions/20260918_canon_004.py` | 1422 | `sha256:a023ac1445a110e1e05af48d54cd98fed969d75c3bc8bb6bbeda5d798d245cf2` |
| `packages/db/migrations/versions/20260918_canon_005.py` | 4328 | `sha256:f0f2ca73c2ddbd7f8be51535b5e76141255545a966078747c2d028f41a72d803` |
| `packages/db/migrations/versions/20260918_feedback_core_001.py` | 434 | `sha256:8af8bb51131ba7a2752df54d98c315fa11adba846b8b000a81d5b6f572fe27c7` |
| `packages/db/migrations/versions/20260918_found_003c_redis.py` | 365 | `sha256:40772c0d9f65d7b299a8a8896dd5ac42c55da165c5a33186b8a4adc9469ff4f0` |
| `packages/db/migrations/versions/20260918_found_008_control_plane.py` | 4626 | `sha256:8679afa05b89c9ad2d40062a8120717879bc5f51c2d17855577857dc74977991` |
| `packages/db/migrations/versions/20260918_found_009_testkit.py` | 377 | `sha256:f4443a1ccbf83122838d04d18e8a2b073e6616402234305ffd9951ed9951e459` |
| `packages/db/migrations/versions/20260918_found_010_platform_contracts.py` | 350 | `sha256:7678a481cb452ffb8cb3179385ed7a45f3cf835529dc2ecf67c27ec79a55b173` |
| `packages/db/migrations/versions/20260918_found_011_architecture_guard.py` | 345 | `sha256:99c4eb3faf5a64ebceb55fa04a9adf6714ed12f5910ae3c49d671d9ad96c033f` |
| `packages/db/migrations/versions/20260918_found_012a_ci.py` | 359 | `sha256:e84502e7bf9df589a0bb594a6856f70c6227106e8d3a8a259b4d832ccfc5c4fa` |
| `packages/db/migrations/versions/20260918_found_012b_supply_chain.py` | 395 | `sha256:d083adad609204a78fa906cf5e229da94b2f8a59db38d2ef8259c9633aab4c39` |
| `packages/db/migrations/versions/20260918_found_013_registry.py` | 367 | `sha256:259c3fbba4c244477182903333ef5f7d7682d2ed8804bb2fe31eacbe7c8d5b2c` |
| `packages/db/migrations/versions/20260918_geo_region_core_001.py` | 386 | `sha256:17ae302791d6d68287650594af40276bf8ca6641c104457e2f746efa0b69029f` |
| `packages/db/migrations/versions/20260918_gov_007_data_processing_policy.py` | 1306 | `sha256:0621dff90d5fe2c234cc44c602c5f8faf1f7918dc5b958db550fca9402d7dc56` |
| `packages/db/migrations/versions/20260918_gov_008_operational_targets.py` | 1279 | `sha256:575dcf6cf96a094a608e9f5a74146e71ac677d1fa5799530a175027f029b872d` |
| `packages/db/migrations/versions/20260918_gov_009_account_dependency.py` | 1267 | `sha256:6972ef03399be9afab7f58650c1acf52aa3a5b83b0d7eb0ce8e11617cee8c727` |
| `packages/db/migrations/versions/20260918_gov_010_vendor_inventory.py` | 1225 | `sha256:e03b77cf20de7bbf049dac954f5e460f40445fb69ba705f33e705a2bafeb6ddc` |
| `packages/db/migrations/versions/20260918_iam_core_001.py` | 365 | `sha256:4b8d29d832208e9b453ed7a6a205c1c42a5657c783e58ebaaeacd1e776bb3363` |
| `packages/db/migrations/versions/20260918_know_001.py` | 17914 | `sha256:5f2e418777604d4ef83ee9916da319bee79a3b5191746dc2d5acf2da40ede999` |
| `packages/db/migrations/versions/20260918_know_002.py` | 8730 | `sha256:a1514c2fc6cf4e0ff90987a8a84402cc2afc115946af8a0f7f82b1b1174bee79` |
| `packages/db/migrations/versions/20260918_model_core_001.py` | 393 | `sha256:056d8cae30c5eb2d5cfcdf39b05ee8730278b6840eb39a3707f59f7ffe64a5bc` |
| `packages/db/migrations/versions/20260918_model_core_002.py` | 380 | `sha256:6e0e3c7bf5f003bda6901cffb21adb729a99aa824660851b918d40e6d26f6ee2` |
| `packages/db/migrations/versions/20260918_obs_core_001.py` | 2628 | `sha256:7c44ff7e0e7e9d244ecb4ef6124db704e218575ab08f5f4f61f17d32bb387654` |
| `packages/db/migrations/versions/20260918_obs_core_002.py` | 779 | `sha256:d1cc975037e2e1eeb975e65ba0e06d5a37f9f8cc264cf1918b246231636ed9ec` |
| `packages/db/migrations/versions/20260918_obs_core_003.py` | 1694 | `sha256:d6487d3ffcb951a71342315e4bba75492e77928269969704ebcade48440ee6df` |
| `packages/db/migrations/versions/20260918_prov_001.py` | 11488 | `sha256:86864d192acdc91ec7ed06c45644c37beedae242539b62e52aa4649177f5f489` |
| `packages/db/migrations/versions/20260918_prov_002.py` | 13294 | `sha256:6bcd5d69580409039560a1c7bb4acbc4fb902ee390b4a1821b933e79d2d40bdf` |
| `packages/db/migrations/versions/20260918_prov_003.py` | 7854 | `sha256:a629f11f4307da4c00fc9554bc55c525cd4549afe2412a6357d0d82de870cfdb` |
| `packages/db/migrations/versions/20260918_sched_001.py` | 399 | `sha256:f22a0b8882229ec7bd941db938c83c53793ef9091eae542a89c7ed8a2d440350` |
| `packages/db/migrations/versions/20260918_topic_001.py` | 1149 | `sha256:08decd45caaf0a80920a3b28f4ebff752a8958e87d99f6585e28db9bf1ae386e` |
| `packages/db/migrations/versions/20260918_topic_002.py` | 3997 | `sha256:4273539c89684dde23eef6eceb14b8d7ecba066d97bd8f27bb032e1a5c6a95c4` |
| `packages/db/migrations/versions/20260918_topic_003.py` | 5210 | `sha256:a99e647ed215488e401ebb2615504e1cdc3c3bd6b9b2f88ef8f10d521008d241` |
| `packages/db/migrations/versions/20260918_topic_004.py` | 3757 | `sha256:400e98b392d2e14412b1b15f125588c17c11269a134d0a3c6d0ecebb9535a3a3` |
| `packages/db/migrations/versions/20260918_topic_005.py` | 3974 | `sha256:0d2f69f70a0162995cef617418cf1c3a68d47f9928a9b0617815376c72f9a461` |
| `packages/db/migrations/versions/20260918_topic_006.py` | 2948 | `sha256:bca5ce339f3d3b125b3625c32e7775657fc659b27ebb12c84a5f72ec0260ee85` |
| `packages/db/migrations/versions/20260918_topic_007.py` | 2454 | `sha256:2b80c5a555dd5e7aa8ed12f9815ca8f2e9ba0d5e3fec1727d13596b7cb7f4f61` |
| `packages/db/migrations/versions/20260918_topic_008.py` | 3072 | `sha256:4354770ff7145dcee3301a36cb8689cff8baacd62b90dbd2484240b07eeb8616` |
| `packages/db/migrations/versions/20260918_workflow_core_001.py` | 392 | `sha256:b866f1d5183bb94adbb0f2532fdbd7af61d96252eba42b6c3c9e5d907dee19fe` |
| `packages/db/migrations/versions/20260918_workflow_core_002.py` | 434 | `sha256:d675e83cacb68e2daa27a85ac1e76446f3ec8bdaf1b6819f2d14d352c3407005` |
| `packages/db/migrations/versions/20260918_workflow_core_003.py` | 415 | `sha256:4901fa4c431738afdae6feccd5934984488ec87022438316dcd4162e379f1c78` |
| `packages/db/migrations/versions/20260919_agent_core_005a.py` | 391 | `sha256:71cb43f99a2a42c955630267ab4be669d95978b247b133e52bc0b6c999684ef1` |
| `packages/db/migrations/versions/20260919_agent_core_005b.py` | 387 | `sha256:c426dff1ba3170118cd398d03eede461aab0ded9712b0767c0630460ff6312c9` |
| `packages/db/migrations/versions/20260919_agent_core_005c.py` | 395 | `sha256:0504e7bb028aac0e1f887bca87986f9207adb79872e60231834190f6835e4081` |
| `packages/db/migrations/versions/20260919_agent_core_005d.py` | 387 | `sha256:f7928bb80062ec1b52aa66119b976e20828f45d2d98877d0b88a47ffab8fce7a` |
| `packages/db/migrations/versions/20260919_agent_core_005e.py` | 381 | `sha256:6d5d591323b54f4151cbe9796d935b43fbb1424118594839aa93e97e10bd7557` |
| `packages/db/migrations/versions/20260919_approval_001.py` | 382 | `sha256:66c342b84f58f287968f8b071824a70de4907504362272ccca2de398db02b65d` |
| `packages/db/migrations/versions/20260919_approval_002.py` | 409 | `sha256:8baab0fae449b2e3488f576c3922f724c14cbfdff629761937ccf81bbe2f4194` |
| `packages/db/migrations/versions/20260919_canon_006.py` | 1721 | `sha256:cfb70812d130f5f7f7e86b2160a7fabf09fd38f985004fa2a7b2113e04a96a40` |
| `packages/db/migrations/versions/20260919_dist_001.py` | 375 | `sha256:8c3aa85dd84401f972eef1b9b3b98ade868e817ec95f0664cf3f3558889f1c0e` |
| `packages/db/migrations/versions/20260919_dist_002.py` | 372 | `sha256:068cccdded716661f4eab3ed81e3b864af8cf81b1ded5141dc5eba7846aa3f37` |
| `packages/db/migrations/versions/20260919_dist_003a.py` | 374 | `sha256:bc1fb7f1cef05c3f6ade5430666cbeb653c76b1b10f27efa78c5e66f80a90639` |
| `packages/db/migrations/versions/20260919_dist_003b.py` | 378 | `sha256:43ec4ec8be23c0b0cd3dff95b4ead0ab8e0755d3d731a2587c09fb196b204135` |
| `packages/db/migrations/versions/20260919_dist_004.py` | 375 | `sha256:4a0e6a1d66c92ef6ecf4c1dc7b98a1700f92170b0471582d99f3913e5d999c0e` |
| `packages/db/migrations/versions/20260919_dist_005a.py` | 374 | `sha256:0be8058b6c75d148134a683ceb80b245a5d247a297a4cd0710acddb2be3d1456` |
| `packages/db/migrations/versions/20260919_dist_005b.py` | 374 | `sha256:23509471a38f7740f3b3f94d98c8a9d0b6b3fb54c26b37fe688309c2e3bb0a75` |
| `packages/db/migrations/versions/20260919_dist_006a.py` | 369 | `sha256:0aab68f8ade2580c9ccb2d8c13a19f5c9585f6afbb2247385004dfcc000bbef9` |
| `packages/db/migrations/versions/20260919_dist_006b.py` | 374 | `sha256:0a557cdfca7aed727f1df623d705ff66959a5061504da0fff62b7b7ceb782caf` |
| `packages/db/migrations/versions/20260919_dist_006c.py` | 372 | `sha256:5ebc095ddd37b93015517063fd7c292081fc99efeaa9649be5953dfdcbd60351` |
| `packages/db/migrations/versions/20260919_dist_007.py` | 370 | `sha256:edebaec22e3e17d4a0ae3be3f91e1937989007ad3e2d6642b6b63ba98dc99610` |
| `packages/db/migrations/versions/20260919_dist_008a.py` | 385 | `sha256:ce51eab777262b24c42af1fb369ef54c2314479adf259d94d6e063d36cb4b193` |
| `packages/db/migrations/versions/20260919_dist_008b.py` | 376 | `sha256:e9cc8c982fe41bd438ca73ee68c514b01133e29a98454979622a254185fbb8ac` |
| `packages/db/migrations/versions/20260919_dist_009.py` | 375 | `sha256:58bce1a6a3890c1781a16382509175e4c7120b52058a25591856294ebcdc33e2` |
| `packages/db/migrations/versions/20260919_dist_010.py` | 365 | `sha256:4759e6c7d751efacce6108959e777ae0659961b62979389595146d6d920cb58d` |
| `packages/db/migrations/versions/20260919_dist_011.py` | 375 | `sha256:874f1036dd0ad337ff0e348ed7f5806c1636b416e3e9a4ec4fd3098b70887d9f` |
| `packages/db/migrations/versions/20260919_eval_001.py` | 7705 | `sha256:365349db445a76767a7314440ce41d75e7f4673de43c4e224cfaeaf215e42de2` |
| `packages/db/migrations/versions/20260919_feedback_core_002.py` | 382 | `sha256:cd2f33bab1653a2f896396ffc09c811b93d733b00015bb34214c1b118a08eeef` |
| `packages/db/migrations/versions/20260919_geo_content_001.py` | 4026 | `sha256:293c8a46b95b8f60a53949ae72e256d802fb791a08efcf6b83dc90d7fef0e7e1` |
| `packages/db/migrations/versions/20260919_geo_content_002.py` | 3398 | `sha256:834e8f781d2d4928e4b99e32fe0bedd1c14fe45070ce6fbf5808d1b238852d33` |
| `packages/db/migrations/versions/20260919_model_001.py` | 369 | `sha256:a613a8d315feffdd4495a3b7f4471d9bfa23ce7d3473ad0798c70c1deb494390` |
| `packages/db/migrations/versions/20260919_model_003.py` | 5975 | `sha256:fbf2950936d2376e36b0a28baefcbb284ee8cf75591e0fdf357a0b68036402a6` |
| `packages/db/migrations/versions/20260919_policy_001.py` | 378 | `sha256:c6806fd5a66621c36e2d151d9cbd9ce9f88153b3f4047e2e0ef72b8cbdce4f84` |
| `packages/db/migrations/versions/20260919_policy_002.py` | 393 | `sha256:6c12507eb7f4a552469ca7db4851061072de69a98e6e991780da40865326f74d` |
| `packages/db/migrations/versions/20260919_prod_001.py` | 384 | `sha256:3fe7b22fd5f19f61b284941bb7d47b8dd538ee4a87c58c963c297c8d10269f5d` |
| `packages/db/migrations/versions/20260919_prod_002.py` | 7195 | `sha256:8ecd8c8d606b691d9305ae4a65a4be72401af6178eac1a716cf965fefac5802e` |
| `packages/db/migrations/versions/20260919_prod_003.py` | 4299 | `sha256:3e1743ff78ec001669057450ac4714deafa6d70370f0261504bc1e9001403bb6` |
| `packages/db/migrations/versions/20260919_prod_004.py` | 381 | `sha256:a73ba3070bf200e7b8ec58cada2e443ef96084f9fb341f731b31b985c4f46a11` |
| `packages/db/migrations/versions/20260919_qa_001.py` | 373 | `sha256:41555413e90b81169f4e92084d6a69afe74a06e835fca4736dc7ebedef969fc7` |
| `packages/db/migrations/versions/20260919_qa_002.py` | 380 | `sha256:5548fe45b777ab628532b7d89ce06c30c1694aebd4a2d7dff13fdb9de7aa4a64` |
| `packages/db/migrations/versions/20260919_qa_003.py` | 384 | `sha256:0f9280cef348781725d5fda884a56a0ad60a18ece931a32d9a66415b91fefe82` |
| `packages/db/migrations/versions/20260919_site_001.py` | 7261 | `sha256:f411f8787b69022b20c81146f457174257c60a6c8115d8c6164aa5e9bfeddd2e` |
| `packages/db/migrations/versions/20260919_site_002.py` | 4059 | `sha256:96b40c5aac8f11e0c46ba13dc4ab8920952107839fa1acf923376334e905508b` |
| `packages/db/migrations/versions/20260919_site_003.py` | 630 | `sha256:a63d2b2680336915586315bd7f0f4fdfbbb79e8e5c3ba4bb369b9ca514970560` |
| `packages/db/migrations/versions/20260920_analytics_001.py` | 14919 | `sha256:e36b7bc82cf576e746f0703485c6bbf10904fa64203163b28d31c5c3ccbdcbae` |
| `packages/db/migrations/versions/20260920_analytics_002.py` | 13637 | `sha256:348b3705a657d380232f47b5f06daec2164987cbef3c4b240a2016b6eaa25f57` |
| `packages/db/migrations/versions/20260920_analytics_003.py` | 6075 | `sha256:e8e530aeb8e111f7b9ad07d1453356c30407ae122aabf0a1dcdeb6555696c383` |
| `packages/db/migrations/versions/20260920_geo_content_003.py` | 10506 | `sha256:1674f19009e76333b571b525a16c00b505b66de8070009f4b50194fba4a04b7e` |
| `packages/db/migrations/versions/20260920_geo_region_001.py` | 17197 | `sha256:4c438d4464ffdc6ac3ab0b48c4c83b772e611705155823f2302480ded2db711a` |
| `packages/db/migrations/versions/20260920_geo_region_002.py` | 19579 | `sha256:f2bd10758a719c1f42f8a614c7281e5226763240c77f842035a0bc1d92ff772a` |
| `packages/db/migrations/versions/20260920_media_001.py` | 20333 | `sha256:b5e4884f6825bad22289bec43f6160934010f30959b548a40d10d58439615098` |
| `packages/db/migrations/versions/20260920_media_002.py` | 26996 | `sha256:fd77e3135c9eb44bee9dbaf5d4001c9a5d4f630a7ea4def4ff6c1882dc6859ab` |
| `packages/db/migrations/versions/20260920_media_003a.py` | 27144 | `sha256:38df522a7d5066252eb7398f2853552c08137d081f011386d7fd127aee898e0f` |
| `packages/db/migrations/versions/20260920_media_003b.py` | 23679 | `sha256:462eebc91312e141c53f0f44fd8590e0c31b77df49fb8e0ab44879042b566b00` |
| `packages/db/migrations/versions/20260920_media_003c.py` | 37836 | `sha256:02b52955b7b9dc1fa312cee7880244463326f543ec4f597893f1a3690fd2a43b` |
| `packages/db/migrations/versions/20260920_media_004a.py` | 24261 | `sha256:1683cfc108314d428c44290ab667df6843cdb4d7ec690d2cbdc01a81ae1edaed` |
| `packages/db/migrations/versions/20260920_media_004b.py` | 21703 | `sha256:aaaafeca87fb2d7c3b27ebb40b20fdd056cdd82c0cbe7a906587602a8ab0b173` |
| `packages/db/migrations/versions/20260920_media_005a.py` | 12128 | `sha256:63c386a19c95507f82467ef249b73788b4c3e881aac162f441293ce0be025065` |
| `packages/db/migrations/versions/20260920_media_005b.py` | 5447 | `sha256:20f4ddac166de90292aaffc9494d12dab34ad0fba565d0bceb61ad591a644eea` |
| `packages/db/migrations/versions/20260920_media_006.py` | 10333 | `sha256:68687c22f7ff8f85338d87ee2806fba4a73a2ea19dc41f81da80e1d3fd68cce4` |
| `packages/db/migrations/versions/20260920_site_004.py` | 10156 | `sha256:f4d91b4bd975cec8b3a4ad10212534b74fe2d3a94d24050ba58524fb03e8b030` |
| `packages/db/migrations/versions/20260921_analytics_004.py` | 5889 | `sha256:8089a4baa467e53588f1f441c73ede0f009f1d9769824c03bb7f0fb5d6455dff` |
| `packages/db/migrations/versions/20260921_feedback_core_003.py` | 5674 | `sha256:10b13da1add198a2164eb569a1d36db7e04cd41476f4f474f140dcd9e88a47b4` |
| `packages/db/migrations/versions/20260921_feedback_core_004.py` | 5017 | `sha256:5867199fffd12a3f1b7ff2a5d307a9109424239ce01a3a48cce72c1b08741341` |
| `packages/db/migrations/versions/20260921_feedback_core_005.py` | 5007 | `sha256:0d4403493036000c945e3c2dfad426b0695607b7917ecc1abbb7b2288a05ef4b` |
| `packages/db/migrations/versions/20260921_feedback_exp_001.py` | 4229 | `sha256:2c3d3255786c7ce4e220cdd47b78f2e41ab3dc876305543302ec30ef361f1029` |
| `packages/db/migrations/versions/20260921_sup_001.py` | 3093 | `sha256:7b01c762b87efc20ebce020c4924e7819d1f35a82db00760a91ff93191f5cc12` |
| `packages/db/migrations/versions/20260921_sup_002.py` | 2310 | `sha256:e391ac9c961dd452607b037f4aa79ea2054abd32eb52319397a4cfbfd106aa89` |
| `packages/local_state/README.md` | 611 | `sha256:06aeb2ed623ba72e5d2e0d5bcf866f8fa034bb6bcd92a86c5813164890d2806f` |
| `packages/local_state/json_records.py` | 2398 | `sha256:b13aa2711fe3b6f08fb8f127d835c77385246b9def8a75b25f3331e2ca9276a4` |
| `packages/local_state/media_coordination.py` | 4891 | `sha256:3d785d12401025f39b87750f88144bd0983ad35b256ac17a2de86929403f359d` |
| `packages/local_state/ports.py` | 454 | `sha256:88fed76398140defd3edc00f666c39b3d35b33f7629d81003683632d06f59311` |
| `packages/local_state/processes.py` | 1058 | `sha256:e109f8f39da56b4400faef76b2d443c250c7ec1c7fd3e621ddfb4ab504a0c0eb` |
| `packages/observability/README.md` | 267 | `sha256:ce35f6193a1241ce4076fb216c2c32d8aa115531dbff41aabd5319938adb9dc3` |
| `packages/observability/__init__.py` | 162 | `sha256:835cc931d3e9b2ca8c458b088fdf9ccb273e7e84296855b0f771de26874d3f28` |
| `packages/observability/trace.py` | 3972 | `sha256:2ea2fa4e8ba7744cf29d79cbec592b5b8211c9a4f2f996f070d9a762aa5ab8c9` |
| `packages/prompt_registry/README.md` | 484 | `sha256:a868fbcfdefca08f5dc1119089c0e17590dd9b003f1b13ac0886d2fc5524bd28` |
| `packages/prompt_registry/__init__.py` | 179 | `sha256:35649091bcfa3d4eeab67bb7b8b0dd2fcba87d11abe2e20f78691506c56ed564` |
| `packages/prompt_registry/service.py` | 30996 | `sha256:45fb04f8ee0e10be724b777840928811ea8526e103de86bc45982fcacf63b49c` |
| `packages/testkit/README.md` | 574 | `sha256:2da92c4febebdcca5cda4c9258989d693cd0aed274ea414c79eed1770a5fd4a1` |
| `packages/testkit/__init__.py` | 470 | `sha256:591c4dd46af751033761ac159b0571f3240bb59436a9f0d5d3655fc6d4b23f54` |
| `pelican_bicycle.html` | 4057 | `sha256:0d48320e2b4311c8e6c8bfc3ec263f0577ac13fdd341605a54a37e1e564ac644` |
| `pyproject.toml` | 478 | `sha256:a749bdca099973b21b97c68195ff20402e54229987225746bbecb7f19c1b3fad` |
| `requirements-browser.txt` | 110 | `sha256:e6d18b18abf171322e708d053871999c954d1986ec517512854ac04655bed0e4` |
| `requirements-postgres.txt` | 102 | `sha256:765da0cc3d64042235dbe67f72a4928dd620218842e87e0ce05cb074cb73ba2d` |
| `requirements-storage.txt` | 92 | `sha256:2c9d43139690ee2ce08db89e1bc8b824ba74d354f341130a8ca5365ad5e83820` |
| `requirements-v3.lock` | 3740 | `sha256:1d6196bb3fcd0f6c2c8063918296a2533ae3616d69088e1576b40bfb52e1936a` |
| `requirements.lock` | 331 | `sha256:2a90a1c133db1f2ef8c3ea009044c2bf101a0461403ef2de3b377d7593a2828b` |
| `requirements.txt` | 184 | `sha256:f499e75325c0d5a6c41040041dae6cefa0c48dae4412af724084f8afdc451079` |
| `scripts/bootstrap_foundation_db.py` | 3359 | `sha256:7953443e78e36a6c9f2ac75bee9ca7e58ad0751fd509b9a887c290b424aa585d` |
| `scripts/check-platform-post.py` | 5650 | `sha256:5eab2ecd1b01f746ece20ce79abaa1e98421aaead827f0c27c495436ddaf5663` |
| `scripts/check_architecture.py` | 4446 | `sha256:9b0cdfd56e275058d843ce1395b809efd290fd11faf4d60740a46ae79a45ade5` |
| `scripts/check_ci_configuration.py` | 2255 | `sha256:5d48496d528cf0ee9449a452a21d6572bdd9f888a6b51c4e73dc83aaf844a5a1` |
| `scripts/check_event_compatibility.py` | 14996 | `sha256:eaf95c341a4d8e330177092a6c3580000774be349e0c3714a8d13b4a24e59a46` |
| `scripts/check_foundation_contracts.py` | 1429 | `sha256:82c82f48dcb9b920d6191866b75496faab406c04c531951cb0d86094403db6e7` |
| `scripts/check_json_schemas.py` | 3615 | `sha256:3d82b6d85b5c364db5b016ad58948864afea6cd654a58ee4be57b7333c9b5566` |
| `scripts/check_langgraph_task_registry.py` | 2024 | `sha256:5a9c085f67d4d9848bfbb9fabe6442649152a678724eebb866f17f6da6e50016` |
| `scripts/check_lockfiles.py` | 3195 | `sha256:876f83cbd6699ce68bd81eb7ea6ee55402fb4cd8a3b609752a46d9fe6e2132fc` |
| `scripts/check_migrations.py` | 7201 | `sha256:48c813d1a614900592da3fdbb7d4c0cb404b97dd2df38f9554580098b92b092e` |
| `scripts/check_openapi_compatibility.py` | 13634 | `sha256:da4b8b65a6b0ed5086f3d689f19f2f0d28a04e1482cdfafd6dc181de31958ac4` |
| `scripts/check_openapi_contract.py` | 5329 | `sha256:410c78acc878525ddee13969da9dc06b26c96538624bb5d81d6d6eed2542b673` |
| `scripts/check_plan_consistency.py` | 23934 | `sha256:26664bc9db73f341258c25e8892950d08c575c8bd384bf3817b9d0da2eef348c` |
| `scripts/check_secrets.py` | 1894 | `redacted:credential-name-marker; metadata-only` |
| `scripts/check_supply_chain.py` | 4800 | `sha256:5fb9b054760c1bf75a8ad0f5bd3d66d032b981223e7e869a061c35f2347ccc5f` |
| `scripts/check_task_card_precision.py` | 2074 | `sha256:c169b6587571faca8792b766760d698cdec3e08fe39d96a13a8282b086ac1bf5` |
| `scripts/check_task_card_registry_refs.py` | 1484 | `sha256:a70eafc3d989942f0fa9e61a27e14d69b5252989f8c1608cd4b8fa6d17fb0c2d` |
| `scripts/check_v3_completion_evidence.py` | 2360 | `sha256:2de829da51edbf44fa23689490a26e2b9e0a41823c64321b4f2ddf27cf47bfde` |
| `scripts/check_workspace_visuals.py` | 10746 | `sha256:3e8d824b3188450f3979ca079b47e5d6c948b66d74c2a7c285ce528109bed8fb` |
| `scripts/collect-content-sources.py` | 1368 | `sha256:3418d648b94c9bcf8846d56cee208f9e7871a3b927fb3cc1016c0a392b2236e3` |
| `scripts/douyin-comment-worker.py` | 15335 | `sha256:7280fbae42c98974245cde286acc7008cdf51257565ed5d56f11c8f8942ab2ad` |
| `scripts/generate-demo-content.py` | 714 | `sha256:3e5cfbb11a4974059f8ad226d664fb38f428132bdbd4d1152e2fcfb74f39421e` |
| `scripts/generate_contract_manifest.py` | 3362 | `sha256:acbaf418c94899097ae599b1b8663924670b7065d44f7b6d1e3f5c6ff2d02875` |
| `scripts/generate_event_compatibility_baseline.py` | 2492 | `sha256:bd02e5bbfa525130241ef76058143fa1c1af21070bab2aeeb1c08e79afb6ec0f` |
| `scripts/generate_event_registry.py` | 7672 | `sha256:0d71e7126aba7c710adc2bec94812b6c2e232e1762b85b8155b8b61e7d65c499` |
| `scripts/generate_json_schemas.py` | 44500 | `sha256:4c520f45815e17eeb9f775d8e73136eb4348a3e9d5355d6c10332406904c92df` |
| `scripts/generate_migration_manifest.py` | 17043 | `sha256:4b36664a13261cfd83dcf06a9862fa90060c985e4f2def91f3e8f4c1a0aa475f` |
| `scripts/generate_state_registry.py` | 1959 | `sha256:853590fcb2159809a39bc09dd7ae3d8541ded167e8722f387292ed4e0d5b7b73` |
| `scripts/generate_task_cards.py` | 3336 | `sha256:c1a41746312aba12ce1130d839dc02f406385a550a37cb9101873a3be770a3f9` |
| `scripts/generate_task_registry.py` | 58473 | `sha256:ca307184e7be636e690103f7ea6702d761bded25009fbb0a21e7cb8b84321539` |
| `scripts/inspect-douyin-comments.py` | 5240 | `sha256:5c6307eec51d3a88e01b9c1f4aa505f958c81a98beea64d3655252e0954681c2` |
| `scripts/manage-console-users.py` | 2430 | `sha256:c9a91223e0f7ab2107945f9ac6a859adc71faa588d2b400d2425f66cf4a61270` |
| `scripts/media-backup.py` | 2865 | `sha256:ce17c484880fb2408e03016a583e19de918c84d9c7a1f844bdd55e506790652f` |
| `scripts/media-lifecycle.py` | 3178 | `sha256:8d1b676de165911fd51f1b8b7fa491f34d14ec24dc2e8ca19dfbe915472dca6f` |
| `scripts/open-platform-session.py` | 40916 | `sha256:941e5fac336dd3b10ceafde77323edffcaf6aecd73999f82c85408f785527f35` |
| `scripts/open-xhs-session.py` | 33986 | `sha256:2ebeb7352f36cca19eda2840b7358ed79616ec77dc59d6ec9fafebe8aac8bd72` |
| `scripts/prepare-xhs-draft.py` | 4570 | `sha256:7513b356e110a17ac289da844b14c3b6e127fbc1433a3e0f4792b6f271ea2264` |
| `scripts/render-motion-video.py` | 14518 | `sha256:98cacb11c53e0bc08678a4638e724f67d0f6bc6f25d37d84f938ed50f6564623` |
| `scripts/repo_inventory.py` | 18876 | `sha256:4cd251ae9082e59ca89641547fff420cd6816a23cb74bd64c7213ecb212cc418` |
| `scripts/restart-web-console.ps1` | 627 | `sha256:20ab63ddb90f1043036389e8d0df3828352e38b2e6039847b3510545466c1202` |
| `scripts/run_postgres_acceptance.py` | 4577 | `sha256:81f747e9348ab1a1fd15b39ae77d744282c87669ce32720f9aed82a74311ce89` |
| `scripts/setup-browser-dependencies.ps1` | 234 | `sha256:a96476f918a1cafd32b118fd383e733527575c31de63c39faf9e50b8294e4b32` |
| `scripts/smoke_foundation.py` | 1554 | `sha256:d4943f9fc0c2899145f5ca99dfa31ef181ff4fcd9e72e17217376de0e5c67c46` |
| `scripts/start-web-console.ps1` | 582 | `sha256:fe46e03fd2143071634967026afdf72018f0ab81905fa23072bee0739dd14d37` |
| `scripts/start-workflow-production.ps1` | 346 | `sha256:4f3a9687a8f223fcf9a89569add4e19fca0120489cda7fc9a345b22b4084583a` |
| `scripts/start-workflow.ps1` | 6909 | `sha256:6d3bdee744bd08f4f076783af5054bd994facb3b3bc748e0b34ade7d162a5742` |
| `scripts/start-xhs-login.ps1` | 167 | `sha256:0f418e9a703934fefad8ea2d83f623eb544f4e7db29ee5b0b64cc1a51fb67cc5` |
| `scripts/start-xhs-login.py` | 2348 | `sha256:975941618ae174769cb781c2a3ba58cd3f4ddd0461b8509544943726a8f87e1f` |
| `scripts/validate_imagegen_manifest.py` | 371 | `sha256:961c2111e24717b0eab461042a8c94d7b070412b27f4e5440d0a3901a8e43ef1` |
| `scripts/workflow-backup.py` | 1874 | `sha256:fe0656f0397ae46bd2e0025e6c0c2ad8deed7f64b2408a1755cf1e2dc2a06583` |
| `tests/accessibility/README.md` | 243 | `sha256:67b53f18b556cac2dfb0a1f0aa5a2828967494b724bcb2401ad100cf74fdef8c` |
| `tests/accessibility/test_site_004.py` | 3301 | `sha256:551f4759f6d8dbf1eb19413fdde54d08b3ae46882095c53e1cdc3069fe84098d` |
| `tests/contract/test_analytics_001_contract.py` | 4987 | `sha256:c02b2c8a8b5bb96cdb2660843d421886d2f57dd366035dc6fc1db4eba479fade` |
| `tests/contract/test_analytics_002_contract.py` | 2539 | `sha256:be2e53b99b9196d3a27b897c4605481d1b2fe7b677cc4d6b849de142ac22c5b9` |
| `tests/contract/test_analytics_003_contract.py` | 1258 | `sha256:c94f348a348fdc5e092b24ce80748e9e83e859a8705ee8737ccbc4fb0527a055` |
| `tests/contract/test_analytics_004_contract.py` | 1219 | `sha256:3c53084cdae90bab072ac71c1baaa6dd78624d0cee57196de34dd1d105278b6b` |
| `tests/contract/test_completed_task_evidence.py` | 1491 | `sha256:bca172e55a0f94a84b56aae7f8cf7ad72b22e567cf4a4fd2f3dc730860e08fe6` |
| `tests/contract/test_feedback_core_003_contract.py` | 1160 | `sha256:6c118ad17e3ac2ce2765b9d58bd02c84fbb94111b1aa42f8c2e6e327a9f5a17a` |
| `tests/contract/test_feedback_core_004_contract.py` | 1163 | `sha256:89a0a9972592c06464b32a02ea6ba2027dffa8102c9487302cf4a60f4b2207cc` |
| `tests/contract/test_feedback_core_005_contract.py` | 1139 | `sha256:f7cb1a91375c7b9409b1d1d2eeb4e60b28f10b68d6e9ab0e6a9ecd917c385bbc` |
| `tests/contract/test_feedback_exp_001_contract.py` | 1003 | `sha256:11f05b69fe421fd0889c79ba01603c70a4fc23a7590435b5e7b9019eee7eff8b` |
| `tests/contract/test_feedback_live_contract.py` | 1543 | `sha256:0e7d84689388d8f8bc9906c55586a51c51df578f6c4aa6d502ac9580a142b17a` |
| `tests/contract/test_found_000_inventory.py` | 5722 | `sha256:a5798f1a6b00c2eab0a28bc7939c7f829e3f3ce89f4d8739a36f5660abf4f0c9` |
| `tests/contract/test_found_001_repository_baseline.py` | 5346 | `sha256:9764b83c70e3a1c050fab9e5a91e6556b4feb43bcbd7c0274f7550d16379be01` |
| `tests/contract/test_found_002_runtime_entries.py` | 6397 | `sha256:b82ac5f7e1414740bdb145c3205d3c381c96beb4b5b3f6d6f3390253a6ef17a9` |
| `tests/contract/test_found_003a_database.py` | 5849 | `sha256:40a15a4f622fe256c6c628b9e5c3f8ddba880e71c99171bc7ceb182b905260fc` |
| `tests/contract/test_found_003b_key_policy.py` | 4149 | `sha256:c1bf20789f207d6da23c7539bb19c5242753adf8aee5d14d7eb341d168cecdd9` |
| `tests/contract/test_found_003b_storage.py` | 8286 | `sha256:4c24577111c3abb2a08514d1f999f5e22002ccd143cacec8cd80b4a62b5bac51` |
| `tests/contract/test_found_003c_redis.py` | 4239 | `sha256:d95e070419aacc867958360668dcc46527bfd1cc95550b279a24aedf2d7a2651` |
| `tests/contract/test_found_003d_task_jobs.py` | 4446 | `sha256:be677e8c283e1027bbde32e47c1bb942adcffa3c541383c4ba778142086d200b` |
| `tests/contract/test_found_004a_migrations.py` | 5860 | `sha256:fd18a11caa90588fe35ac9eccf0dd0376eea911097fb6ee2bb0a9db012752473` |
| `tests/contract/test_found_004b_outbox.py` | 9873 | `sha256:e2e1160d3ad259b7e37f2890df1c8b490ee41875fb77beaab3ac523045f1655d` |
| `tests/contract/test_found_004c_task_claim.py` | 6565 | `sha256:1e2ae5de1cb4abc651048784ecf6f201a4ad64f77005dd5d19a753eb07d598ea` |
| `tests/contract/test_found_004d_failure_retry.py` | 2175 | `sha256:1a4687ff8bf195f4db84ca7b2557736b7f64976ec546f5c21b432c003325aa53` |
| `tests/contract/test_found_004e_replay.py` | 1106 | `sha256:8e5cccd455fca11f93d06023242e9210c699201c89d899eb7c70539ccbcf3539` |
| `tests/contract/test_found_005_observability.py` | 2262 | `sha256:5da9e665d6be6ede7b63091852d5636d611cd266ded1d576fae61dc79d3d4b37` |
| `tests/contract/test_found_006a_metrics.py` | 3196 | `sha256:7e64102d59ae71613e939a03b91b8bceb2fd2020a92dee2c4ee529dcee361499` |
| `tests/contract/test_found_006b_tracing_cost.py` | 2408 | `sha256:399aa54aa948b8f92070a8a5e8b620e1a235c37cc545599b16b08cb03af647cd` |
| `tests/contract/test_found_007a_constraint_regressions.py` | 1182 | `sha256:56b27d491259247f881452dfa3d3677b537e20815dda7f2e05422d77b74f2b0f` |
| `tests/contract/test_found_007a_openapi.py` | 4295 | `sha256:5f68b68118748bc66a490827d360fa2c0de3ce381251516c5a3f9b4055056556` |
| `tests/contract/test_found_007b_envelope_regressions.py` | 7675 | `sha256:cd67b80602031931744e0fb5cc916e58bd7680648af13596af900da12813bd9f` |
| `tests/contract/test_found_007b_events.py` | 2821 | `sha256:258bc6855f61a6d65ea3e52e0826a86e2cfc772b5ce7291b939f08f3cf1de4a4` |
| `tests/contract/test_found_007b_versioned_consumers.py` | 6539 | `sha256:fe424bf97ac2063ff2f2ca65a8e56360cee99ecc9eed9f2171f0f3c222d92f6f` |
| `tests/contract/test_found_007c_agent_output.py` | 4382 | `sha256:4675955355eaca37e178581af6227343fc5c9b0b2f0b9426ee2ed98906f292d2` |
| `tests/contract/test_found_007d_approval_schema.py` | 1789 | `sha256:ac1ca2a8753d4b2296161cbe70409357ea97c032946539ac31cffc6b4619e4e6` |
| `tests/contract/test_found_007d_core_schemas.py` | 7330 | `sha256:05095b495322a29d5f2e847fc56bcd364a65c713c0bb317d18269f2396bf44a8` |
| `tests/contract/test_found_007d_cross_fields.py` | 3896 | `sha256:4fad8e93c35e024a11bebd9d83d02090d6531dbc0b9b41220cab8d9d74a3d5bd` |
| `tests/contract/test_found_007d_gate.py` | 1229 | `sha256:678238cba60d8cd213a1c1168cf0397b42a324c4931ca1b1831691258daf19a9` |
| `tests/contract/test_found_007d_observation_binding.py` | 3881 | `sha256:1b6342f8110602da073489209d4212dcd0fc780d1fb41049b619966f9f239e5d` |
| `tests/contract/test_found_008_control_plane.py` | 3017 | `sha256:8e09975f51234053475a1264a20273c9912af7b8ec28f4d514d5ad3257433b14` |
| `tests/contract/test_found_009_testkit_contract.py` | 1989 | `sha256:0938ca98a8b8f3b00953d9e5f2b812435aa2aeeec6bfe315bc2730a79e525156` |
| `tests/contract/test_found_010_platform_contracts.py` | 3355 | `sha256:b8c9d4b226f66f652629120f4d31d36a4f16298fc8acfb4da5d0abe7ac9fca95` |
| `tests/contract/test_found_011_architecture_guard.py` | 3911 | `sha256:886fddde9ca23ae6334d00fe522057272bae9739718437785465f66a569b8e68` |
| `tests/contract/test_found_012a_ci.py` | 1865 | `sha256:aa238768786a7f0ccdf5ee15d2b17087176160eac5a92607a319cd1f887c1b5f` |
| `tests/contract/test_found_012b_supply_chain.py` | 739 | `sha256:0871b4658949d6e8123306af3fa4bf1a7a7065053aef704358d500add6dade07` |
| `tests/contract/test_found_013_registry.py` | 1113 | `sha256:1d6bead1334e272f3b4b4037de58c317d4f6bfe009ba4f746745e7460b26c5f0` |
| `tests/contract/test_geo_content_002_contract.py` | 1500 | `sha256:31ff3a1cb9e10d3aecb18fee607f6592dfe96067f8721a4b5ca02b3cff0126d6` |
| `tests/contract/test_geo_content_003_contract.py` | 3013 | `sha256:1b235f70d890c0f702b27dae456573088f5b56dc4e225b1f3b06521a57c97d59` |
| `tests/contract/test_geo_region_001_contract.py` | 3171 | `sha256:ababd01827b423cb0b9d91e80c967033e190353cb8eee44d92263d6851ec4a5e` |
| `tests/contract/test_geo_region_002_contract.py` | 4232 | `sha256:289ca29f221cc8bfbb9112502b7f28384215a18dcd69b360ab4adf353624e4e1` |
| `tests/contract/test_geo_region_002_migration_contract.py` | 1222 | `sha256:7a028951ead34b54aff6c665b4c88e29f9bd5b54d5ff59bd1dde351f780a16f8` |
| `tests/contract/test_gov_001_migration.py` | 1344 | `sha256:2d37df5c941cc2695ea893f9395a100d1a05e7912bdfb4a9beefec4e8d7338d3` |
| `tests/contract/test_gov_001_scope.py` | 1471 | `sha256:c91d71f5e7a459897080681731cb11bc0d919fe4b20947c840270a02503e4456` |
| `tests/contract/test_gov_002_release_levels.py` | 2032 | `sha256:5682980e9080858f61d62f9127c2d0cf3e6f41d277a3572f80b9c27ff9ac4007` |
| `tests/contract/test_gov_003_raci.py` | 2482 | `sha256:13240fb950b79441cb6cf06d094cddda924ddd776f12476d7034c883a703ee11` |
| `tests/contract/test_gov_004_risk_policy.py` | 4993 | `sha256:942419b156fe8cd2511e15f2769bb9c2d9df5cd9917eb173598720e3702056d7` |
| `tests/contract/test_gov_005_policy_card.py` | 4160 | `sha256:03144caa15339f27653c7369f2639a90652022e5f8684d105954c4328a3e95f2` |
| `tests/contract/test_gov_006_tech_stack.py` | 3071 | `sha256:a86bffa4f99acd84ac4da9e2013e01babed6735365ce8cdff1ab3e574655b7e3` |
| `tests/contract/test_gov_007_data_processing.py` | 4760 | `sha256:3dc27ff464c2261e8ebffef63169d1ae02bb6392f82133001aa5a751c859745a` |
| `tests/contract/test_gov_008_operational_targets.py` | 4099 | `sha256:dba5dc806b9141fc972c6eb44bc57a9260677571e216b98237643e60b40fa5fc` |
| `tests/contract/test_gov_009_account_dependency.py` | 3569 | `sha256:83c55d506bc1ba6afd56fcb385cd15b17f49b51c2da2b6671d17e835d061036b` |
| `tests/contract/test_gov_010_vendor_inventory.py` | 3242 | `sha256:4180fd845bd7f635d1995b771a9783109115e68fecc217c1fd79d48295031cb8` |
| `tests/contract/test_media_001_contract.py` | 4714 | `sha256:c28bf9e4b4034d2fc1c56436b9ca1dc847f849a5ce827d175dc4f74c0c677056` |
| `tests/contract/test_media_002_contract.py` | 1870 | `sha256:f255e962a3bf10df68f855d146b5a24d3e16c51d4ac7fa0f963019069e325d62` |
| `tests/contract/test_media_003a_contract.py` | 1738 | `sha256:8b04b8fc92cbadfb4a996b377955bde34e10da76a3063028a8b1427b5a96879b` |
| `tests/contract/test_media_003b_contract.py` | 1936 | `sha256:d7db8fded98cb58b8068d8ab70d166c55eeb68519bdc6d3fa1aa9018bd60f12f` |
| `tests/contract/test_media_003c_contract.py` | 950 | `sha256:199973d20035dd7d0150347c355a125827e934fc7b3de28e119a92478e77e640` |
| `tests/contract/test_media_003c_postgres_sql.py` | 1615 | `sha256:9f2b5649b2cf46236d490d2b141e6d57e545373ff7e395902fe2d99ac25f46f1` |
| `tests/contract/test_media_004a_contract.py` | 1887 | `sha256:732b4e450b76d55344d0fc6750e646c17f4a18e6135faeb2a0ae25d5c24af9b4` |
| `tests/contract/test_media_004a_postgres_sql.py` | 1535 | `sha256:38eecdbe87bce0c3c0deeb8a9f5de6df2ab2c4a24a7bc4c0f6783fd65da93c87` |
| `tests/contract/test_media_004b_contract.py` | 3676 | `sha256:23fdcec15a2bba5eb257f7ce5468a82028180a8c205801b9e0510e200a372e01` |
| `tests/contract/test_media_005a_contract.py` | 3298 | `sha256:f5f9c1c4b411c72e7d515376aeb5d017afb7f2bcb0f8bd1b6dca51ea04b59df3` |
| `tests/contract/test_media_005b_contract.py` | 2070 | `sha256:5af289ff9dec687acb6110e9a059ab5eea3c94307f5d61e35b3a1081d75e43bb` |
| `tests/contract/test_media_006_contract.py` | 2947 | `sha256:53801d03e636fb5df116228d78d0ac9e1bb5d6d458c5151039d6f18d18098c35` |
| `tests/contract/test_oauth_contracts.py` | 1863 | `sha256:2b741fd546d45759dfb2f3ac68657f18079f28ab4f8a242cf7e9f9cd107514c9` |
| `tests/contract/test_site_004_contract.py` | 3388 | `sha256:2ebbd601970e57f4b0a0ff38a6b73931366195fa6dc0fcab764cc371f01099b6` |
| `tests/contract/test_support_contracts.py` | 454 | `sha256:de0fff4656c2b8f799eb59c02ed09f65e77b398ba93a6261bc8c8eb1dec442bf` |
| `tests/contract/test_v3_completion_evidence.py` | 431 | `sha256:0cf69884b7ab756709d78d1e085eb440a70309ae4f2a0240a894ff4f1a038919` |
| `tests/contract/test_v3_task_precision.py` | 1012 | `sha256:965e2696408d6b9c0c2ebe59ed21270bcf422a30c88a9339005eac1dd03c3b8d` |
| `tests/contract/test_workspace_shared_boundaries.py` | 6981 | `sha256:31cebe9db83567914af4dbbfc838ecc2863736e0d4c76245f3f105dcd1de3538` |
| `tests/e2e/README.md` | 216 | `sha256:96345feb84990c4d1eaf3f81c73ff3441dfbcfa7febddf47790b0d74ee83cf45` |
| `tests/integration/.gitkeep` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `tests/integration/README.md` | 258 | `sha256:570256ea12f94624066798edc37cd4e70e4e40023da3db5a8c5b95e48d040a65` |
| `tests/integration/conftest.py` | 365 | `sha256:4fa599d39fb04f37b5ce20a11d4268412f9279c7763778bdbff2b7f5b50d322f` |
| `tests/integration/test_account_connection_models.py` | 2603 | `sha256:0010037103219db11132813afa3bd804570c4e17cf81c9890a1f62c4dab0e71d` |
| `tests/integration/test_account_health_api.py` | 5065 | `sha256:664c68ca4fc5821c8586fc2caed862b5f23fbd54bf3e4746fcf4ac4385b70422` |
| `tests/integration/test_account_health_ui.py` | 5748 | `sha256:f89413b1226f332fc7032ae721a8767888f84b15115182944fcccdf3bd74e1da` |
| `tests/integration/test_account_management_api.py` | 1715 | `sha256:c0fa903f0e5fe1c46e73e28502a4ae0df4d565b4d104f7027ff2b0747859e31d` |
| `tests/integration/test_account_matrix.py` | 2611 | `sha256:4d8ee1ed56cfa005bc0d9e61d20373a3d64c056b59809fb8a33cefa3458cdffe` |
| `tests/integration/test_agent_core_005b_research.py` | 3331 | `sha256:aeb34e595d9f7de2b9eb3d7254c21f93621f626582ef7e28d079cd885d483136` |
| `tests/integration/test_agent_core_005c_rights_provenance.py` | 4273 | `sha256:dc43f6e36b9acd71957dd25de842d7056fc6677f17d778f6d0e14cf8b42c6e4b` |
| `tests/integration/test_agent_core_005d_transform.py` | 3519 | `sha256:93e23f23f7971bd5aa0e44937806296a702a7b264be9fbb7608bdccca349a664` |
| `tests/integration/test_agent_core_005e_qa.py` | 3319 | `sha256:be2777b0c2fca85343454e3eef8883c3cf978ab6f9cfcfc31456faf76d7ecd7b` |
| `tests/integration/test_analytics_001_migration.py` | 3955 | `sha256:9c961125d7748430470dd4fd4b490bb59e0c3616dbd05568f92cfb1723a0eece` |
| `tests/integration/test_analytics_002_migration.py` | 4686 | `sha256:86af5fed30effa76c78a04daace40df75a45513357b9419d9f8860ec641845c6` |
| `tests/integration/test_analytics_003_migration.py` | 1940 | `sha256:fda681b29b8efb7da04987b66895ce324f50cbb325c26c35cee8c4cdd6e8d762` |
| `tests/integration/test_analytics_004_migration.py` | 1887 | `sha256:c2e57b4cb15180a535ab1ba909417987f26fb96e1c34e3307fe5a9863277c672` |
| `tests/integration/test_audit_persistence.py` | 2334 | `sha256:e452ff075aff2a31f72ef1b495eadc468d3b13ab85b9fcbeb1d39f4f5ffb29db` |
| `tests/integration/test_bilingual_motion_canvas.py` | 3164 | `sha256:b499046b4cfb0d3550491097a979eede9889c936ea167b298f696e54153e1a55` |
| `tests/integration/test_browser_capabilities_api.py` | 3485 | `sha256:e738d9c9844837814e2cf1893138b245c5f601e12e0bda23303eb2d2186915d9` |
| `tests/integration/test_browser_capability_panel.py` | 2957 | `sha256:bba6bf1c98988e3075749eb7da6ac13e5e0697ea65a3072ad687da5d0cfc115a` |
| `tests/integration/test_browser_job_binding.py` | 15250 | `sha256:534bc393d2534ba54422bdaeae2c099e034a56004ccd7a58bd9c01755e35dd5e` |
| `tests/integration/test_browser_recovery_api.py` | 5666 | `sha256:67112367b5a6b4c8a548f7adfa97326a166c4918c923fd68e548842b57629926` |
| `tests/integration/test_browser_recovery_ui.py` | 5211 | `sha256:7cde7ad1550445365d45be39898beea932af26aa1b3b369bec6f4d2978bc3746` |
| `tests/integration/test_browser_scheduling_api.py` | 15408 | `sha256:67194aa34c2186f88df9529a8dba68462491aaf91fb0ecee29829751427d9042` |
| `tests/integration/test_browser_scheduling_ui.py` | 9140 | `sha256:b9d85c22d7294226dcdd038a6e92cec602b2f87e8ff4e4c3d9d99ea8472a2b15` |
| `tests/integration/test_browser_scheduling_worker_signals.py` | 2767 | `sha256:754cd890bf51c09766f54fe7e4769a628f3d339d49d1b0ce3badad3d20200c74` |
| `tests/integration/test_browser_stop_boundaries.py` | 5402 | `sha256:4ec01bbfb07f1b911cd7b52d4183518b2deb907dbd4f769e0b2429934c2499b6` |
| `tests/integration/test_browser_visibility_controls.py` | 3067 | `sha256:918fb1fe9f755cd250a15c685f336405748844157cb03067e63e61d79c7b0303` |
| `tests/integration/test_business_backup_api.py` | 4171 | `sha256:5e171b60351ad989e0f32a6390055807b668508f66ad539741aa7ece1113e5c9` |
| `tests/integration/test_business_backup_ui.py` | 4649 | `sha256:bc2f228cfe385744bd7841f7221c1c0dd28cf60448c81fce46ba06a490aa9c53` |
| `tests/integration/test_canonical_content_api.py` | 2537 | `sha256:749b7dcac7b61ce853324f1820e761dd128bef8ececd77e8d06d12b7bed774c7` |
| `tests/integration/test_collaboration.py` | 17054 | `sha256:e7b4ee1757f88832bbdf14009cd8ac201d013db73756ad8bdf01a1302ae02327` |
| `tests/integration/test_column_performance_api.py` | 6993 | `sha256:8d72744b68772da47dfc832e50217720f9bfc03a1afe6087f008d2be00205ab1` |
| `tests/integration/test_column_performance_ui.py` | 3865 | `sha256:f0cc60790789834b7eb47bfd98b260a7f916d107292986334b2c5f42b5a694a5` |
| `tests/integration/test_console_api_recovery.py` | 2402 | `sha256:52763e57459a4367086cb3a17192099652e82f3a17a12b50d92392c7e6b4e0e3` |
| `tests/integration/test_console_auth_api.py` | 15237 | `sha256:81d325b61f6b20f8c96c8ae43afc2d039c9e25538adbeb15c104a850612dc687` |
| `tests/integration/test_console_auth_ui.py` | 7443 | `sha256:9dfda69f15d906131fc15d9c8bc98aee087ff9fc63989ee924ec0c559cced7d4` |
| `tests/integration/test_console_startup.py` | 7923 | `sha256:50f1da57b6f9ff00fe045785f0d8d5250068975a36a769782fe409bf4570155c` |
| `tests/integration/test_content_costs_ui.py` | 2659 | `sha256:2361b4eedc3c9a24a90eff0dc06269a240df40860cd2736f25a963a2e9459a34` |
| `tests/integration/test_content_editorial_rewrite.py` | 6096 | `sha256:9129874acc401c53d1129de848818fec81d61fe7fc0f43f44610dea1c7ab953b` |
| `tests/integration/test_content_image_import_ui.py` | 13137 | `sha256:33cf74bd597010f5fc33c6f851709344ac9e739effbf5220907797cc43a6b96c` |
| `tests/integration/test_content_performance_api.py` | 11994 | `sha256:7226200818a412aa98b90bf38af9aede5f83d45fa27809afc7f076e43169a75e` |
| `tests/integration/test_content_performance_ui.py` | 9913 | `sha256:78ab23986c287ae6b9a07b9eec7e1b791b876a9c13457e3d1692119b32ae6353` |
| `tests/integration/test_content_queue_api.py` | 4318 | `sha256:a6c2c0abaa515edead443b52ca51f20ed2aacd9bdc913b0fe10f260e4d22d486` |
| `tests/integration/test_content_studio_terminology.py` | 5834 | `sha256:eb76e9705d896790ed684be05d42a359b618063c0e3ef48eedc44d202cc32e37` |
| `tests/integration/test_content_studio_video_qa.py` | 2753 | `sha256:1891b3434980894999fa42620d67f3bb99fd356f6230cdbe6296d4816ceaeb33` |
| `tests/integration/test_creative_quality.py` | 4338 | `sha256:7955e37923f074234dd460bd7b254e2ffb9cda2bdae291f4705878f28770cd48` |
| `tests/integration/test_cross_locale_fact_review.py` | 10761 | `sha256:fc72fa18e345419cf8dcc1a3629dec2589b2999a0d8e39b0d4d4b9563e596722` |
| `tests/integration/test_cross_locale_fact_review_ui.py` | 10060 | `sha256:7bf98b0cf320e7bf827c9526a01fc49d30b758a070240351562808736086b2c0` |
| `tests/integration/test_deletion_persistence.py` | 1743 | `sha256:03051ff7f73c0ce051db5aa42992a7db9787f890445bdc86917883398edd3b65` |
| `tests/integration/test_design_tokens_ui.py` | 6544 | `redacted:credential-name-marker; metadata-only` |
| `tests/integration/test_dist_010_fake_workflow.py` | 3873 | `sha256:c2f9a2c888d72461adca1c54ef5cf9f38a33abc9d91739350187b6475d1e18b3` |
| `tests/integration/test_dist_011_webhook_ingress.py` | 2546 | `sha256:a104f88f335d27cb6ce374538aa4f0665e711f73cd8563991860b1b50816e8dc` |
| `tests/integration/test_douyin_comment_jobs.py` | 10718 | `sha256:98b476aa7325a722f9f71ca16b72dbd5f2d65885db641a63739c105f736442ed` |
| `tests/integration/test_douyin_reply_binding.py` | 2689 | `sha256:e1a821b36f1e61ddd12fb5915d418d6b6058ebe7fba2c2e42be1954ed253cfe3` |
| `tests/integration/test_draft_revisions_api.py` | 6037 | `sha256:c6426f0d0c8ee2963e3dcd3cf5e604e31b3f296d7ccd4f07cec96f231da42c36` |
| `tests/integration/test_draft_revisions_ui.py` | 6727 | `sha256:9dcd3731ea9050dc2e41d94cd517b66db804cfcfcef767039414906b0ac63401` |
| `tests/integration/test_eval_001_offline_gateway.py` | 3754 | `sha256:62ea17719380d0bfe8ff02c5604f65538126e539d66d9511b4249f32fd359798` |
| `tests/integration/test_feedback_core_002_recommendation.py` | 3445 | `sha256:f4f72b1483662263fffe10edd6088f0059b6d96960fee3d174f28cbd8923fb97` |
| `tests/integration/test_feedback_core_003_migration.py` | 1560 | `sha256:d4218b6b6509873791d10494372662724706275b77beabacbad2d6df75867a59` |
| `tests/integration/test_feedback_core_004_migration.py` | 1568 | `sha256:95d8d92bc90a6e05acf10ec785f5a4bfa54493a14296b4e46cb255e195bcf546` |
| `tests/integration/test_feedback_core_005_migration.py` | 1561 | `sha256:fb4a5ebc7036d5036f8bdfd3db679a76aaf635e242b3426482817219efe75809` |
| `tests/integration/test_feedback_exp_001_migration.py` | 830 | `sha256:63b447eb038b8f7537bbd285b7f69aec22b279849e7f0d9079baf03203a75c10` |
| `tests/integration/test_found_003a_connection_fixture.py` | 594 | `sha256:d7757405ec895a6facb387b5894ee66f99507e51f9745b52c7b34a63c78559be` |
| `tests/integration/test_found_003b_fake_storage.py` | 537 | `sha256:36a68758eb09d2c44ceaecc36b5154b7eb4d35bd10e63a9a5f827c21b187f03d` |
| `tests/integration/test_found_003d_polling_config.py` | 2968 | `sha256:c46fd2304f7e9afbaa7b12abcbae6b5e7b687d8df590f6abc19125d0615e1dab` |
| `tests/integration/test_found_004b_outbox_integration.py` | 5671 | `sha256:1f14669b2cc614fa22e8cdb7f13acb130848641361e51a58a714a139db8b0792` |
| `tests/integration/test_found_004c_task_claim_integration.py` | 4647 | `sha256:a0a8e8e7fde647862976ad6bb62c6e29d946731ca6ca1b3b1d249a9dc2cce308` |
| `tests/integration/test_found_004d_failure_retry_integration.py` | 8909 | `sha256:1999f2f038753487034fb64cf7a22cb871cdcc1b5125f23af024542c8930004f` |
| `tests/integration/test_found_004e_replay_integration.py` | 9009 | `sha256:eacbbdd5857cfbfe3a0247a13b1c851be0e546edf56d52fe40dc5917c949331c` |
| `tests/integration/test_found_005_observability_integration.py` | 2752 | `sha256:a20785fc9cd242db5e4a2d70a912c173f1b7614660499b176b8e5fb680ddbec0` |
| `tests/integration/test_found_006a_metrics_integration.py` | 4569 | `sha256:6b3c9f40a5d097baf5a50d3ab31f46a0d653610c991d29c9c99e6ca494268d47` |
| `tests/integration/test_found_006b_tracing_cost_integration.py` | 8293 | `sha256:d03e1ef4c6de0054140bf17a9a3fa4c1a5497d49cd89de2fcd598de728257bab` |
| `tests/integration/test_found_007a_openapi_integration.py` | 2071 | `sha256:5cdbd86ff22857bfd99133fab95acabe2016295bb0b2782ff7c89fa9a04f2c7d` |
| `tests/integration/test_found_007b_events_integration.py` | 2768 | `sha256:c5a0c992c9e49cee41516faa92ea533271779f83a1ed3d4095b82c067ba41df5` |
| `tests/integration/test_found_008_control_plane_integration.py` | 12176 | `sha256:26d0ca3815212091dc8f9f1275e7c4b984ceb4ff450460c50605bb9811027766` |
| `tests/integration/test_found_009_fixture_storage.py` | 3085 | `sha256:e67ff0525f06c2fe687e1c87e72591a49f8f8825f8acab8cec3172b6ee35389f` |
| `tests/integration/test_foundation_bootstrap.py` | 1923 | `sha256:22082f694cb3dc26f8db198413e94927f4826236207c074242a22078c856d0a8` |
| `tests/integration/test_foundation_failure_facade.py` | 5271 | `sha256:25a5c7198e5d4ae620483cc81456bdfb6899fc08b433858fa539df5c45c3a7ca` |
| `tests/integration/test_foundation_worker_runtime.py` | 10062 | `sha256:c44ccdc96c529ddd1c038b53a831b3a7e78b214074f9fa8720f063cb6ae29386` |
| `tests/integration/test_generation_job_api.py` | 2306 | `sha256:a848a95cbdfe619f877736ab292901b5947cfe93aeb128f95daee19a0ac33520` |
| `tests/integration/test_geo_content_001.py` | 2157 | `sha256:3666dc3fbdd55d6e508d5dc00b19caf25a6f8583e95689b295d38c32e5b70e09` |
| `tests/integration/test_geo_content_002.py` | 2067 | `sha256:6d827e393070b1af2a9f92cabadfb20c81409c0a624988430a6c0bc76e701a14` |
| `tests/integration/test_geo_content_003.py` | 10848 | `sha256:710f9126acbb2bdd70b981f5ba638746e0d1c6c76261511f6237066e6f692821` |
| `tests/integration/test_geo_region_001.py` | 9472 | `sha256:0e589217ef35770992e65fb3fe3ecfa16b6535719536b6c85089d5a41f4da5dc` |
| `tests/integration/test_geo_region_002_migration.py` | 5258 | `sha256:b6d79c8ce586bfd073229e93ea13e6dafed1a3f89924cac72a41c46264fcae26` |
| `tests/integration/test_geo_region_002_site_render.py` | 3785 | `sha256:afae8865f2007e8d1156d080f3710881008245e60aa54c37a2b42d15acece5c5` |
| `tests/integration/test_graph_persistence.py` | 9613 | `sha256:8104c7d8e2c45c7b09210f5d14ec8fe906d5e729ee54fe6eebfb0830dc2ed983` |
| `tests/integration/test_human_handoff.py` | 5812 | `sha256:2a867527c5417a1a9ce6fa1527a02c796cc29a7cae0cf1275d5829326c8e1fad` |
| `tests/integration/test_iam_core_001_api.py` | 1363 | `sha256:c3283404357af43840ae92229afb6be3dd697231ee7b906e9efe968077a8fc82` |
| `tests/integration/test_impact_tracking_api.py` | 3114 | `sha256:b4a832afd852988269a3d1e0f47eea72390d58faf1ae7a7e44af02774b990e3c` |
| `tests/integration/test_impact_tracking_ui.py` | 7197 | `sha256:ab870de20a3bc35ba9e0e6be13114f532337b211b4bce50a5c2545b94affd858` |
| `tests/integration/test_knowledge_api.py` | 5551 | `sha256:03c0770225bf822cbfb5806102a6235c4504e4b54a6597375eb4a6b3301b8db9` |
| `tests/integration/test_knowledge_core_api.py` | 4321 | `sha256:a36ada0937a51554ff631ede84a41f52a677f1f8733a6ac0b5d455ecc1d4f699` |
| `tests/integration/test_local_draft_api.py` | 41742 | `sha256:35e85446f13ad5229791a9800c807472c21b547978b21e4ff624a787d9bc70c7` |
| `tests/integration/test_local_recovery_drill.py` | 3886 | `sha256:1569e5e166abcc5256ad4484d42ac24440917313f19063679cbb108736110f61` |
| `tests/integration/test_media_001.py` | 6752 | `sha256:29f7feaaa7ee8c0f1b036b1a8f81eaf80a7578658fb604c04c7a6abf8d51bf34` |
| `tests/integration/test_media_001_migration.py` | 8617 | `sha256:17bab71f8fc760ec9c56c4bbaec08da605b86cce643525b879ae798c121b1033` |
| `tests/integration/test_media_002.py` | 5968 | `sha256:cd808a46b300e48958aa6b251973d10034430b8fa07bb401e94065c13cbda40e` |
| `tests/integration/test_media_002_migration.py` | 11700 | `sha256:afd147ce9baef4e528aacb05e22211a0268f41ead5774ff8e35ba5e232f0744e` |
| `tests/integration/test_media_003a.py` | 5662 | `sha256:02a50e661cd730c0c9a2691860311a71f25747a30ad4888c74a3a640132d3521` |
| `tests/integration/test_media_003a_migration.py` | 6645 | `sha256:2cf7cd7aca5a6c2e3f998483954cf01b20a9d17f8dcdcaf9b412e9ca69e81169` |
| `tests/integration/test_media_003b.py` | 2479 | `sha256:fb653641297615611fc6a934f8272c412ff431d6b43ddb3cbc3612a657f71f39` |
| `tests/integration/test_media_003b_migration.py` | 6939 | `sha256:26fa3398b950fa38fa84f4b21f15c5e927403af63e16bebc9cae61e2f11b3411` |
| `tests/integration/test_media_003c.py` | 1390 | `sha256:abcabea07488e4d5b8c3c1bb93234f7b791e2bfbfe55dab5e990b3874191b058` |
| `tests/integration/test_media_003c_migration.py` | 6245 | `sha256:848ed1eb91e21b0d14a492f405ff4b293f4e0cdaf08d5aa7ad0d22f61173b14f` |
| `tests/integration/test_media_004a.py` | 3378 | `sha256:37022f3a3eb197912cfd0e4863cbbb8c3f1ef8d4ce2eab68982c97f39a4fe830` |
| `tests/integration/test_media_004a_migration.py` | 8534 | `sha256:bad9ef55dfdaf9bc889bf8bac8351244c4adda7c6a9d0c8ece147d8f989a2d87` |
| `tests/integration/test_media_004b.py` | 3348 | `sha256:5ae0c0dde796ee3b664aad392412d3a269cb84523e236ba2e3c68cdec523817f` |
| `tests/integration/test_media_004b_migration.py` | 4108 | `sha256:3b3762edfc279b25d82d6f301472c8197c692a5ab672473ee1638b1433a0e9b6` |
| `tests/integration/test_media_005a_migration.py` | 3798 | `sha256:a4f16607189e26c13d0d4f9ef72f8017c69a0e12a721357a43220779dffb9971` |
| `tests/integration/test_media_005b_migration.py` | 3046 | `sha256:3efab055e35ac8c4578dcea702c87fe79c4bad31c747cd07ee7912dd3cdc9e15` |
| `tests/integration/test_media_006_migration.py` | 3279 | `sha256:2a7926cf168ae26d947c962b968e504484075402b588bfecb594038e36998ae7` |
| `tests/integration/test_media_backup.py` | 47084 | `sha256:f636cc8ae6c42da5608f29b131ad5b13ae120294115e6969504464868d72d992` |
| `tests/integration/test_media_catalog_api.py` | 24578 | `sha256:8581499447733aceb65583d1c108c423528a53fba26222331238024717cd3713` |
| `tests/integration/test_media_workspace_ui.py` | 18600 | `sha256:2b79d7d83a2a6cbb61287ec340b0f3e13f990d63634d3ee965bf614238fe4e10` |
| `tests/integration/test_model_001_optional_provider.py` | 2151 | `sha256:131516641fa1f53e066369be0ee598e6be53452d1b1343399a54277f1c5dd3f8` |
| `tests/integration/test_motion_scene_cache.py` | 7416 | `sha256:bf98a2d2cb8acc1d22e7a8e2979f59d9f1b438e98b92a3f2a613b12d06ad6cf0` |
| `tests/integration/test_motion_shot_library_render.py` | 3882 | `sha256:1e26985bb0d92655753c51398082e427e5b8254a74063023ee4c8dfddf90a875` |
| `tests/integration/test_operations_policy_api.py` | 5281 | `sha256:f4743fdc60fd02292f1a28bb414ddc355f83a7e87ab3f54e700d928799dbf4fa` |
| `tests/integration/test_owned_site_api.py` | 10034 | `sha256:d292993b85365f07d5ef5f369193474d997639143ea3aad01fa9dc5db93be753` |
| `tests/integration/test_owned_site_ui.py` | 5841 | `sha256:679c492b3477221a6ab6a70548fb68712ee0d68a939fd4d503e35887e2b216b7` |
| `tests/integration/test_pilot_expansion.py` | 10759 | `sha256:a0195ed04dc0040b32652af9871d0bc3f6aa6c9659bea5a5a5f839ec00c1acf6` |
| `tests/integration/test_pilot_expansion_ui.py` | 3394 | `sha256:30617492462d07266a7fb5762f3803920115c34beab38909bdff90b800150461` |
| `tests/integration/test_pilot_operations_api.py` | 1845 | `sha256:7c78d756701199e5ed615ea650d5a454fade1e8887dd5f434f7ca95e23766f48` |
| `tests/integration/test_platform_browser_api.py` | 13813 | `sha256:1b3bc85700fbe9db75aae2c3d9d37f8c05515892eb74fab5c15192293523c179` |
| `tests/integration/test_provenance.py` | 2026 | `sha256:db7aa1930fcb3748bb92d7aa8d61cbffa87d13e2457fe802a2a6dfdae0cc01bd` |
| `tests/integration/test_publishing_experiments_api.py` | 8096 | `sha256:5baf12a76639655c2bd1778e7f6bfdfe3fed864426daf73034310013f09a145b` |
| `tests/integration/test_publishing_experiments_ui.py` | 5393 | `sha256:07ac494b7750658c1d8cb8fd351028d363112ebc2bf28ded4be09664337b9f9b` |
| `tests/integration/test_rights_api.py` | 2407 | `sha256:be0571c8aa05f479b0ed194ce7e50fbef7239750315ffd54685410cb3013341e` |
| `tests/integration/test_rights_guard_api.py` | 2323 | `sha256:2c296283aff863411ea4077aa4bc7c9f20b7a0775969184e2c53695a8ed61320` |
| `tests/integration/test_s3_storage_protocol.py` | 12982 | `sha256:bb8cb7c13ecdaed0ed90da2e45e6b688ba87b825ed20694266ec60419be29408` |
| `tests/integration/test_shot_library_editor_ui.py` | 15894 | `sha256:6da845b3b3ffa3a34c475e29751a0fd87f1bb5183752cb1033792e555bac6587` |
| `tests/integration/test_site_001.py` | 4254 | `sha256:9f87611aed2060ec2cace1dd97b66cbf439f018caa25d923bdd33b6f9bef1099` |
| `tests/integration/test_site_002.py` | 5055 | `sha256:6130607e6d95891c95d3bf14dcabca06892a47dde084a4f751da313ec04bebb7` |
| `tests/integration/test_site_003.py` | 1217 | `sha256:c230593e7fc0b90c29164ef5fe352d4d5757ea84c9fc3a9aa43badc199a0eb8d` |
| `tests/integration/test_site_004_migration.py` | 5758 | `sha256:15b0e347fc25e518d77fb0de0ba05e2c7d0a06f1977c097d45e3c9e9437e885d` |
| `tests/integration/test_site_004_quality.py` | 3008 | `sha256:423f149ae8a7dc658dc3bb6e7a1f01b1cddf7782b98c425f4fc3f1b55dc58b18` |
| `tests/integration/test_source_collection_api.py` | 5878 | `sha256:e8f64987e15b5b9f24ae43e0363662be1a266a59362130992deae57832a4a687` |
| `tests/integration/test_source_library_api.py` | 14078 | `sha256:6f2d5e20adce15ec9bdc011775dc7e793e1770d9032f29d377552e51790f5af2` |
| `tests/integration/test_source_library_ui.py` | 22398 | `sha256:f2a2cefeadcb725f9b26b3bd5a8eae37f211ce3fad7da6d665fbd6798764e8bb` |
| `tests/integration/test_studio_contributions.py` | 11031 | `sha256:22be2bd7625c78c7bf754c201e409258bd6b2907145c4a3ef4a7cb3698f0619c` |
| `tests/integration/test_studio_contributions_ui.py` | 10474 | `sha256:f642b723c814e7adb349395ccfcc740acda1ac0fae6d2e3d2581fde1d7f60936` |
| `tests/integration/test_studio_experiments.py` | 7336 | `sha256:a6879a2757f614a17668d6e2f8d568b96ccaa6a1e5f8f0f1141d76c3910b6489` |
| `tests/integration/test_studio_experiments_ui.py` | 9144 | `sha256:8da96f62c6abf43251673f08f28db387f5180e0ff94565848ee16303421988f8` |
| `tests/integration/test_studio_series.py` | 6633 | `sha256:e8c626c0f9a34fce0fd78aa8d2e4b27d68ace9182bb1f054c6d1e142c8e1f67b` |
| `tests/integration/test_studio_series_ui.py` | 15201 | `sha256:25b24edb2a8e4aac190bbf4dbccc833758683d26a5fb30869f59c4d8577f3c5d` |
| `tests/integration/test_sup_001_migration.py` | 767 | `sha256:b661169ed1d211497899b47ca8509228692728f6622aec9124f5a67bc310f29f` |
| `tests/integration/test_sup_002_migration.py` | 905 | `sha256:cc9d517d384a26ce4e3e234654b866c679fe1938ace2ce7b0a3216ff16bdf435` |
| `tests/integration/test_support_account_context.py` | 3246 | `sha256:4a64c53adf6c6a87469e7ae3dc304780e7ec5acd13e6ca95768c8f25d09b4cfc` |
| `tests/integration/test_support_handoff_api.py` | 8691 | `sha256:10839393cef7a38ed14733862183e917e2b6609fc34fd18deb3457aac0786e23` |
| `tests/integration/test_support_handoff_ui.py` | 19735 | `sha256:33b71a35f4debeb4f399323b74d90cc8a5b3a8102c4130454c3336d6fea6c62c` |
| `tests/integration/test_support_knowledge_evidence.py` | 21018 | `sha256:8e5622838d0df4f623ebd45f83ca899b1d27ce53b5e0c884d1f88ecb8f3a930a` |
| `tests/integration/test_support_knowledge_ui.py` | 15480 | `sha256:b95769992ad6890c9c76b5c4ba2d599aa0d1bca3eb17634bfc749e4dba6fb985` |
| `tests/integration/test_support_reply_quality.py` | 5432 | `sha256:65e833351edf0c81fb09a41d8145293d83703feaf7bac72a0817dd16be7b5411` |
| `tests/integration/test_support_thread_api.py` | 6466 | `sha256:cfea557b8a652a50b6fe87da2d023da89bb3d5b4df30f4b19c60a9a3d849b295` |
| `tests/integration/test_support_thread_ui.py` | 20181 | `sha256:7f040daf526591e606c280c4b171bf0409fa28b2b4917c07b727b087384a15bb` |
| `tests/integration/test_terminology_api.py` | 4210 | `sha256:c6f25bea3677fe143b5ba5dca4ab984be3f324d6e6ab0290fc21b7f0b9bd58ae` |
| `tests/integration/test_terminology_ui.py` | 6604 | `sha256:15744d7efde821f80b0246ee95fc3e7b527d648b79702a1d76702f60fbc59f89` |
| `tests/integration/test_topic_brief.py` | 6631 | `sha256:25aed5aaaa66fd4379baf0dc5904ee3ecc40ab8f18bcfb19ce27f69dff2df48c` |
| `tests/integration/test_topic_calendar.py` | 3646 | `sha256:2686a434e0ca4e0ba836b578f62862f89fac13be4b8c0b0ef32af2ec1d45f76b` |
| `tests/integration/test_topic_evaluation_api.py` | 8083 | `sha256:92b682ab8ef0dd2e492f2d324a7ce04d2dd0a22c98e074d2ea6efb5e0aef7a00` |
| `tests/integration/test_topic_evaluation_ui.py` | 11007 | `sha256:0c3c0e0a2fbbb5d103d37442eed474c987fb3f50548941c7fcc561c02234fef5` |
| `tests/integration/test_topic_grounding_api.py` | 7559 | `sha256:634535efec3ce93b7b8e352b11b41c457102c1fe21bfe6e2c06ed49c483be681` |
| `tests/integration/test_topic_grounding_ui.py` | 10698 | `sha256:fb5737237fc55fd4e0169d834feb5c0b96be901b27baeb320b8022b87c25867a` |
| `tests/integration/test_topic_opportunity.py` | 6862 | `sha256:fd202749b10b3032f3915a0ca9da7ef8c36bd07f7fab3452b2e6ee80c42762a3` |
| `tests/integration/test_topic_pool_api.py` | 5623 | `sha256:2ab261a3d71707f53e4378a99524822403c7e9734db94f814b4b34ff89aab3e9` |
| `tests/integration/test_topic_pool_ui.py` | 9796 | `sha256:56d7c3e64e5fd0138954fb71342d4e8c203791e84b798f844ac21af500f8944c` |
| `tests/integration/test_topic_signal_import.py` | 4840 | `sha256:36ae3ea7653ef5bc8e5b50ecd4bf55ccdb9a6047224820c3c2d76ae542b86c75` |
| `tests/integration/test_topic_state_machine.py` | 2371 | `sha256:0e797f21c994b5e3178773728d72234f2ce5af5c00e62119e21ba58dc3a96659` |
| `tests/integration/test_topic_taxonomy_persistence.py` | 1534 | `sha256:41c7d10f5bc698700ab003b79f744b19527536f7a92be6da4b418bce9d4b14b5` |
| `tests/integration/test_variant_draft.py` | 2154 | `sha256:6e89890639ca7dfbc402bbd58311ab2fa016f14ed9ae549cfaf9cd01fcf8e42b` |
| `tests/integration/test_variant_store.py` | 9112 | `sha256:eb2b51d6803ccae72681ffe4a7ed713ae2b325aba6e39bb79d6166f2c5d635ea` |
| `tests/integration/test_workflow_core_002_api.py` | 3084 | `sha256:685caa20237ee7b0becaa99c8189ec0f30ba2b1188cda9f54687ed32e903334b` |
| `tests/integration/test_workflow_launcher.py` | 7284 | `sha256:55e4edf7970d9bc69c36d05a8f48bb1e8d5908e409b475653e46da092a246ff2` |
| `tests/integration/test_workflow_runtime.py` | 8348 | `sha256:00525c8e1ce2dae8d7c5affd02011a328457b540f8bd13b434f3cb1a4f03c149` |
| `tests/integration/test_workspace_accessibility_ui.py` | 12385 | `sha256:97f6dbaa7037092fe983fc5b7a4020deff479fb65ef0c7f83317bbc5b9f4c7dc` |
| `tests/integration/test_workspace_navigation_ui.py` | 14194 | `sha256:b0231843f74aae49512839c1b2da8dc3713c840dd0f6812f5e183426eb41f959` |
| `tests/integration/test_workspace_recent_ui.py` | 20541 | `sha256:fca249b501c185a56d16e9c61d6825a506adceb20353a3856ce145bd31825400` |
| `tests/integration/test_workspace_state_ui.py` | 29219 | `sha256:2cf5374d121643df167294e66efe73d11109d78e5c54f9887b955dde3e2d7f44` |
| `tests/integration/test_workspace_ui_acceptance.py` | 31377 | `sha256:95cc0b2ab556d136c5d28ce5588f16237c0aea174f6dd3c08c565a78c9562a84` |
| `tests/integration/test_workspace_visuals_ui.py` | 5441 | `sha256:5526b1cbbcac2e64bf8749b7a932aff4008c770b68ba12edaa5f154c213d07e9` |
| `tests/integration/test_xhs_browser_preparation.py` | 4071 | `sha256:91a2fd4ad9e72e4ede6b0961351d9c3a0f1a0094cdd709ef71bef958b75f81a2` |
| `tests/integration/test_xhs_inbox_import_ui.py` | 5782 | `sha256:072cc0b45042ebe569ec2715980cf17ca8217366fee2652f6943377bb2ddf126` |
| `tests/integration/test_xhs_inbox_navigation.py` | 7779 | `sha256:c735daf117174aad1f5d587c704a51e37b84c6342f02cd3ef41ae2b59c47a230` |
| `tests/integration/test_xhs_inbox_operator.py` | 6829 | `sha256:bbe124f2c3c51892568d0fc4364a9d256c441a2f7d613771873804148c7cf4b5` |
| `tests/integration/test_xhs_launch_status.py` | 7832 | `sha256:a951b987bb20f39b17aaf670f8f1290abec5002bf3d45496f6f197afd2cb606b` |
| `tests/integration/test_xhs_reply_authorization.py` | 8737 | `sha256:75fd317596d83917d925b510e8e4678156efca90cd7a27081f62b77d3a168af3` |
| `tests/integration/test_xhs_reply_ui.py` | 12964 | `sha256:4377054f8950bca21369519c5c3817caded27e641980858e47b3776926b0cc9c` |
| `tests/integration/test_xhs_reply_worker.py` | 6878 | `sha256:e8c8dad78aac880bdfc06fcdfcbdc35db6fd9a39618024c83898636a7713b0cf` |
| `tests/integration/test_youtube_browser_wizard.py` | 7993 | `sha256:0e71927b71705a4adda00ebe56cc45705c53317fb170ddcfa6e531b1defdc457` |
| `tests/integration/test_zpproxy_responses.py` | 3995 | `sha256:9e663d08998287ee185ae2e9d35badce22d5e87d2bb9cf50a472cdac3f6fe766` |
| `tests/postgres/conftest.py` | 2159 | `sha256:c7c67b456fac9dbe40d6739484759657e787e00b9997273b9542408c2ba21176` |
| `tests/postgres/test_foundation_workers.py` | 12974 | `sha256:62cd502e8c8b0e424f58c302fea49af670837129fce93f76016b36de3ecb2c61` |
| `tests/postgres/test_graph_workers.py` | 11624 | `sha256:26eaa05f1667cc89a90d2d44a57571bbf03b30b52d601301d726eb5e0fd0b91b` |
| `tests/postgres/worker_probe.py` | 2803 | `sha256:659bbc6a7f301417000d241e0a779c15963cbf108fcf818ee6f9d19d1b4a7a9a` |
| `tests/replay/README.md` | 265 | `sha256:9fee8beefbef9dfa662759a30f00e82177fe2ff53de5b737fb74c64ec7e4bcd3` |
| `tests/security/README.md` | 233 | `sha256:885531c96c32b9f721256f9aec8f4c4ca0f0b21d257ac46cd4f5bc7c59902fb8` |
| `tests/unit/README.md` | 279 | `sha256:e415d88e64126c5e05e8dd3b28a3651122bd997c918aafd208d099779e511bd0` |
| `tests/unit/agent/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/agent/test_ledger.py` | 2245 | `sha256:d413f7f018846701187602d02fbc40bc76658bde6971554e9010c8c77a028be5` |
| `tests/unit/agent/test_planner.py` | 5060 | `sha256:47f4255316bc7afab31e5087fd311e36b6e441d04c2816f638747479522e7148` |
| `tests/unit/agent/test_qa.py` | 6104 | `sha256:eadd03ae6182eac85a50cc75217c51ee0dfdb4be156a7a8b639102109ea2fd05` |
| `tests/unit/agent/test_registry.py` | 6134 | `sha256:ed5defcdbcaf05eb0dff446478c5d507b14c8474731662caac0b3f3ade37afe3` |
| `tests/unit/agent/test_research.py` | 6026 | `sha256:35b7844ad6ad2415d0a5f6ae2f07d045295ebc8afc8c3bc4392ee3e861a8ba79` |
| `tests/unit/agent/test_rights_provenance.py` | 8379 | `sha256:74da859874a000967e9a9d78459ae2730ed12e5397cefeda9612bb4db8d13ddc` |
| `tests/unit/agent/test_runner.py` | 9507 | `sha256:b3b037f001d0698e461ab0e9b804155a999180d1fbdaf1a7535cae89935df3c9` |
| `tests/unit/agent/test_tools.py` | 3061 | `sha256:34b106cf259238d9c01e6582e92d274a4c7257ad653c217defaa2e32d0970f12` |
| `tests/unit/agent/test_transform.py` | 6970 | `sha256:d635aefb1db13bad814d72e93e45e7a585510cc7b5e9210a0e4acf6c2769dca7` |
| `tests/unit/analytics/test_geo_quality_service.py` | 3769 | `sha256:512797456e244b8315308da7dd19ab84b36fdfa80328bad9f76d12ad4bb18b0a` |
| `tests/unit/analytics/test_kpi_service.py` | 4711 | `sha256:774c61c7b4966084008576f3a5cee8651265a6133e833a9c4acbe04e8f8a6831` |
| `tests/unit/analytics/test_metric_definition_service.py` | 7349 | `sha256:892bbcf137d16e8cd4f41496c4267b31483b5e91e68f845972364b0e9bdd90ac` |
| `tests/unit/analytics/test_observation_service.py` | 8492 | `sha256:1920ac6645431a2fe07bf2d68cdff19e281384de6fd84a22c684f8d0baedcf2b` |
| `tests/unit/approval/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/approval/test_service.py` | 9258 | `sha256:5c583e34ac7b9fdd164159454e525ca83a6c4cce3a7d7911b748c2c69bce1c9c` |
| `tests/unit/audit/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/audit/test_deletion.py` | 5218 | `sha256:5f1ecae683a837c4aa942f5d7ddebef083676f38f4e1acf6990315c36aec3e9f` |
| `tests/unit/audit/test_recovery.py` | 4427 | `sha256:5e66b3b31481d95bd81261e1c49b235342f2c417574c89df716b2c2eace8d1e7` |
| `tests/unit/audit/test_service.py` | 3843 | `sha256:cb1a1f7f06a6a0160d7b69394a5214ebd4d987a91b4d681aee50c49354ee0b42` |
| `tests/unit/canonical_content/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/canonical_content/test_lineage.py` | 8279 | `sha256:a95c413bfe0bba140849cc79de3e5e4653f96729cd5ec536ec0ca28f5cc1a9be` |
| `tests/unit/canonical_content/test_service.py` | 11957 | `sha256:abbc3c39c086159a4a8abb8e998bc011c9d1ceac6009356e542024ffa3d7912a` |
| `tests/unit/content_studio/__init__.py` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `tests/unit/content_studio/test_audio.py` | 2068 | `sha256:0d603f102dfa407c92317c9f1faee94f1b8f012ab9d7ea78409c95deeff41104` |
| `tests/unit/content_studio/test_contributions.py` | 4910 | `sha256:3209fff173debafecc2b0b05fe8c55000468b016c2e9d2d657002396718d5ee1` |
| `tests/unit/content_studio/test_draft_revisions.py` | 3698 | `sha256:7850123640fbaf810c3e23132fa3318e9fd34158fce0d583928dc835367b0b68` |
| `tests/unit/content_studio/test_editorial.py` | 2242 | `sha256:f661ae1b7b6bb3b77bf8d5cce3680103ed2840316611dcb78303442fc4e94efc` |
| `tests/unit/content_studio/test_experiments.py` | 7659 | `sha256:385f63ce59b201637d126088b1674132638fa29e01bdcbe551273499ed887b65` |
| `tests/unit/content_studio/test_impact_tracking.py` | 10615 | `sha256:93bcc8adeb52415104382d9e49e7bf0083b10fcd101500658fde432708bd6caa` |
| `tests/unit/content_studio/test_jobs.py` | 2309 | `sha256:92bfbd13c5cc8227c3e0faa85463d4092c2775a00c2c980c297345d7a4f36caa` |
| `tests/unit/content_studio/test_motion.py` | 7910 | `sha256:c80bec6b6490eeb744c0a5c5ec93081e05dcce5d5109fc8fd408445d03d64182` |
| `tests/unit/content_studio/test_performance.py` | 6603 | `sha256:2a37bc9527eb0909f3e90e48a7f4729705171b0385f9f929819aa8bc9dea0989` |
| `tests/unit/content_studio/test_recording.py` | 1073 | `sha256:6bf9553bf93002f078267efd73ba73de8e85106d47cdaaab5cff9f0d113e07e4` |
| `tests/unit/content_studio/test_series.py` | 9569 | `sha256:6a9cb7177ecb1620173b7bd7b1916803a593fbb404299c54f4bc659bd5325d47` |
| `tests/unit/content_studio/test_service.py` | 8549 | `sha256:2b84515f1743dea6ee12bac6b5a3dcbf1eb6d7f3f887bc6f10c81bee598e27fd` |
| `tests/unit/content_studio/test_shot_library.py` | 3039 | `sha256:5edc376ec31f689b9f082ea2bd8c9c6f0381cca95be7be2949610897814a7d6c` |
| `tests/unit/content_studio/test_source_collection.py` | 19899 | `sha256:ceba4c23a3dea07a06129ff93a072f28447997efcaf67cba8b59d7683b42dcb5` |
| `tests/unit/content_studio/test_source_import.py` | 2935 | `sha256:0682e9ffe21f8ceb6cb07a97b6c2c79b2935bc6e2e8d8c55b6f6bd1aaecebcd2` |
| `tests/unit/content_studio/test_source_library.py` | 23579 | `sha256:dbc506ca1c431c89cf40e1609876dfe4bba04cdcf8d0d3a92f42c6c42d520c0c` |
| `tests/unit/content_studio/test_video.py` | 4724 | `sha256:6a6a270c86473fcc24c93ee7da411944975c2c631b499c83d6eed507285b6306` |
| `tests/unit/content_studio/test_video_qa.py` | 6171 | `sha256:7cecba0b1b00a26f306c369245c58c1efdb6329db4fb64b0b61a57c43d49d829` |
| `tests/unit/distribution/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/distribution/test_deadletter.py` | 7146 | `sha256:78fb94a1d751506faeb31c97025146fc8723fa82cfc762cf063a2ad487bb7f47` |
| `tests/unit/distribution/test_fake.py` | 4935 | `sha256:3c7844f857957a6c427a6c2e61466ec3563f1bdb31e0dfe2aa62d502727f153c` |
| `tests/unit/distribution/test_idempotency.py` | 5275 | `sha256:e1d327118fc663480578e8b13db0b3bfd8ab482723f70112952dc257ba533946` |
| `tests/unit/distribution/test_killswitch.py` | 7333 | `sha256:5f3f40fb93441dd3b440323e0424580c44ff3e495c1d0299e2687888a8162fec` |
| `tests/unit/distribution/test_manual.py` | 3650 | `sha256:de860d93829f91cbbb786c7f2b5d654e224535d6ee75ef6cdc8be34ffbc9b566` |
| `tests/unit/distribution/test_matrix.py` | 2927 | `sha256:6ac0beb57627bc02f4a2810dc973b52fecdf1f7ee38d8c2eee516fec93f43838` |
| `tests/unit/distribution/test_package_storage.py` | 5416 | `sha256:9bc913d94d4522a9c8d7b76cd4ca9c6fcc3be429469fb3383b4fb8ebf7587594` |
| `tests/unit/distribution/test_ports.py` | 3500 | `sha256:5d0eef3fdd4898f3ac3ce9b69f4fa314331abe8e6dd19146fdf85378a8a20177` |
| `tests/unit/distribution/test_reconcile.py` | 4869 | `sha256:1a51e89ca697f6f47858b195f607ca5e32a479af00d299a581d4c3424ed71674` |
| `tests/unit/distribution/test_retry.py` | 3348 | `sha256:3c3b22b9a3676c294beff6b5bba4916809f49e30663bc4db2c57b1a60f1b4437` |
| `tests/unit/distribution/test_service.py` | 8968 | `sha256:fca383367dd5c685457d4d9789a9dc2636b3c6db3861ce7d92838450b782694c` |
| `tests/unit/distribution/test_target_immutability.py` | 5115 | `sha256:ca7a974b8a3707133e46eba2d28adde23807deee427a8e9bbffb370faba2b637` |
| `tests/unit/distribution/test_vertical_slice.py` | 4566 | `sha256:7529450a9cd7faa11346c4a8d1e6b9bd0c3b1c3b02abac02d897155a1e84e736` |
| `tests/unit/distribution/test_webhook.py` | 6973 | `sha256:537b8f9c723d718250a88671422cdd402f420b769df4ff7b3aa2bda3881263a6` |
| `tests/unit/distribution_account/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/distribution_account/test_connections.py` | 11310 | `sha256:dfb7d7f02b51ec30a1906bc5fa97265ed7b284a09ebceb3694e6efed3e90db88` |
| `tests/unit/distribution_account/test_service.py` | 2183 | `sha256:dbb69b4111573082c0ccd3b9df9343e0d095485b68bebe2a1f53c0c64284685b` |
| `tests/unit/distribution_oauth/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/distribution_oauth/test_service.py` | 8357 | `sha256:36f16ad04fd84b6a5ae0b07ea360c075e1ec9ace522a72f5b1a2f8d9d84cbe85` |
| `tests/unit/evaluation/__init__.py` | 1 | `sha256:01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b` |
| `tests/unit/evaluation/test_service.py` | 13593 | `sha256:8c43e124e34f0cdd273956544a605950c0fafb0968dc33cd397ced680cf85187` |
| `tests/unit/feedback/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/feedback/test_contracts.py` | 3376 | `sha256:60007fb04c741a20e2238c148cb68c329f3ec7c320132c041787ed24eded1225` |
| `tests/unit/feedback/test_experiment_service.py` | 2694 | `sha256:78047a112087db7fe60195474b173eb7f27e009884478ca1cfd42e9a9af3c93a` |
| `tests/unit/feedback/test_feedback_action.py` | 2864 | `sha256:df2cc7ea43f4b7b6239884265a8281d83903f7c646b6b817a1480e5bedc994d7` |
| `tests/unit/feedback/test_feedback_item_service.py` | 3120 | `sha256:89636224f5babc5a90799ae44629cf300a02559515eaa4273dab14c5b60fe00e` |
| `tests/unit/feedback/test_feedback_recommendation.py` | 1965 | `sha256:247e51639867e51ae644caa8cb6537babea926ba2d66e66bf36b8011341dcc8e` |
| `tests/unit/feedback/test_live_feedback_service.py` | 5314 | `sha256:7614459aa3cf3d6087c3437c45e9a08a8ac8436a3de9b07607bfe4c692d65a8e` |
| `tests/unit/feedback/test_recommendation_service.py` | 5842 | `sha256:1168315911a5ff22fe7db84dc81b8742558ba6240e07662f52951ffef8c8140a` |
| `tests/unit/geo_content/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/geo_content/test_fixture_service.py` | 12591 | `sha256:e13929d890dd1e40483478a673ea23309582570ad395f447dd9a4859417a7e59` |
| `tests/unit/geo_content/test_geo_run_service.py` | 15284 | `sha256:451c4c28f45ad7d6bff3d67f63c18513eed2088ca2bec3043178ab77354184ee` |
| `tests/unit/geo_content/test_rules_adversarial.py` | 13989 | `sha256:cc1c05796229cba4a3d1908252ee6a39677539e0aa2b7e82fef97ac8732159a8` |
| `tests/unit/geo_content/test_service.py` | 6738 | `sha256:322554c3ff314c9bd4d87831166dae1581b837ee388fb7e1f220dce7d8b44e83` |
| `tests/unit/geo_region/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/geo_region/test_policy.py` | 13090 | `sha256:fe5cb263373dfd3a99741c45652338e7395dd47245e1580343a578812dc25835` |
| `tests/unit/geo_region/test_region_service.py` | 7672 | `sha256:7116042513909a930f6e433fc5022c85faa9bb8f998172cae167c7116ffe4c62` |
| `tests/unit/geo_region/test_service.py` | 2041 | `sha256:344fe49b22e6b678243aa5d872a88219302348be10462d8a816f28bd4ccff8a0` |
| `tests/unit/iam/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/iam/test_console_auth.py` | 5985 | `sha256:4cf4ddcc6e329feb6375433ecc67e142a9a6730d3ffc818e94fb88f0d0bdc3bb` |
| `tests/unit/iam/test_console_permissions.py` | 13321 | `sha256:8a84223af039c3b71aaadceee3cc0358515518762b84dc2411955734b4b23ce2` |
| `tests/unit/iam/test_security.py` | 6076 | `sha256:cd6bc1d38aa07bd577dee1472b7f5ecee6541db12b3d4cb2ff9eb860b4b8955a` |
| `tests/unit/iam/test_service.py` | 2409 | `sha256:5579edad6fce25f18c5e4e28a5e577c32a8dab9d42c0ebee05ec0c0d267f5d0c` |
| `tests/unit/knowledge/test_core_service.py` | 7449 | `sha256:754eadf9335c2756aef23f6d9348a57ea304ea6b1a2e98ae2f4057ef327af255` |
| `tests/unit/knowledge/test_service.py` | 8254 | `sha256:aa099f88ed45c736687b093ac5a71eb61ace7f4748fd512e4cea3397b4f6fe39` |
| `tests/unit/knowledge_site/test_site_page.py` | 7758 | `sha256:d718d969146dd748af2e84f4e96a82da812f6c50cf90a36342f57067f8f2e628` |
| `tests/unit/knowledge_site/test_site_quality.py` | 8992 | `sha256:264174101944e5b8a2d5294c5e646373402e9183cbc2f91c9074122f95008300` |
| `tests/unit/knowledge_site/test_site_render.py` | 9583 | `sha256:c1487c0c6db9067e3ef10c928b67640e158433764b329108502489637c0ef04d` |
| `tests/unit/knowledge_site/test_site_structured_data.py` | 7296 | `sha256:8f1f17a9f896b708b0c0a6b6cb9a9f95fc51ff6a9f9b09651ae5e0de32770b13` |
| `tests/unit/langchain/test_compatibility.py` | 442 | `sha256:3a95861167aec72cd390952b74c974b35dec957ecbfd7f6f1161e0acd8f45d34` |
| `tests/unit/langchain/test_ports.py` | 2486 | `sha256:b57de9da80ad98c5b951924734fcdc245e8a03e9afe874b785f2df4e1a159c71` |
| `tests/unit/media/test_catalog.py` | 15843 | `sha256:01b0ae9285a2e4fff048ad0c4c426896c12723d3b6bf064ddd818003d6112418` |
| `tests/unit/media/test_download_ticket.py` | 1153 | `sha256:b34bc006cdefcda661c4cb47518ba4c5ec9b9852500ac736371e06b40d71a934` |
| `tests/unit/media/test_image_manifest.py` | 3581 | `sha256:c0823d5d8eda2b4e30db376e39a5cc0997cfe968eeb824d8e840a4efbc7783a6` |
| `tests/unit/media/test_lifecycle.py` | 14762 | `sha256:334f43c1bd6d541a1348eb029aa950c8ce39e05d5f486c9f81a1220e1e60a7e9` |
| `tests/unit/media/test_media_asset_lineage_service.py` | 6276 | `sha256:118a6060bd8c54cc5ed92441879100876d676779f7ace7a2c56db285aa454bec` |
| `tests/unit/media/test_media_content_qa_service.py` | 4361 | `sha256:ae8ddeea938b2130023b72449ec2381cdc2d93b416707cf026117bf83884150a` |
| `tests/unit/media/test_media_coordination.py` | 12989 | `sha256:bbd753d2208663cca1dfa43e1c8a8f65d62dace32bc9c688b5c0f81b37456479` |
| `tests/unit/media/test_media_output_spec_service.py` | 4006 | `sha256:5b2d32ab01833a035a27fe7e59dff3f58032bcf0dd8d6f64202759ccf2284f75` |
| `tests/unit/media/test_media_qa_service.py` | 6031 | `sha256:b867b29588194ab76956b1b110c301a59466d6447921f3c0273519db2b033940` |
| `tests/unit/media/test_media_render_retry_service.py` | 8468 | `sha256:be390ea544ca3969a6b685abab7e19e28b49c64642c88c806d1864f2333ad30d` |
| `tests/unit/media/test_media_render_service.py` | 9219 | `sha256:6167c005906c92565d47408119219c694a2aa36f37e7dd75462e983410d36b33` |
| `tests/unit/media/test_media_script_service.py` | 10869 | `sha256:aa39f2bc285d34512f93b7dc4f1f534374492fc611c0702f4dda6f861f3902fe` |
| `tests/unit/media/test_media_storyboard_service.py` | 12387 | `sha256:9719332380bd3f6654f93a92c37b385a5371f651848ddc04ea9386d0c627bb45` |
| `tests/unit/media/test_media_subtitle_service.py` | 8694 | `sha256:1252ddb20a29841985bab23eeb8b5bad28fc450eea2c8a1c54c968c88f839dd6` |
| `tests/unit/media/test_media_visual_asset_service.py` | 9457 | `sha256:7fedcce2de13c154051e0acd5c20dc1c00048494ac55c08587db93a5a12565bd` |
| `tests/unit/media/test_workspace_references.py` | 12310 | `sha256:4150b13856097793dc3bd58c3d4ddec9e4e32039ac4e6f255110d6a08c37f5aa` |
| `tests/unit/model_gateway/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/model_gateway/test_approved_provider.py` | 7170 | `sha256:f7dfc381a28a7e731dc1770a5c86509acb4121c2319b6ee686361deb4724f452` |
| `tests/unit/model_gateway/test_budget.py` | 7668 | `sha256:15d95f18f9eaaa2e96431cdd1388fb325397c2015d6ea2dda20e88d2579b7402` |
| `tests/unit/model_gateway/test_gateway.py` | 1824 | `sha256:342241ba3e87acebc0eb333ee8d767dfc97fffd7291af75f8cf6e4cd9b6714c5` |
| `tests/unit/model_gateway/test_service.py` | 1961 | `sha256:4bd2bfbb43e7e20b0a43645b207ada2d060214d673521b3bac19f04df9f697f7` |
| `tests/unit/operations/test_account_health.py` | 10182 | `sha256:9aa868f85223b25f89d05d6ebd9f76df264e0db0c5159bb025d7b68d647dcc33` |
| `tests/unit/operations/test_browser_recovery.py` | 2826 | `sha256:85ab51197baa34c973ef5856bcb0274ee0d04a342888208c474ffa14566b47ad` |
| `tests/unit/operations/test_browser_scheduler.py` | 13790 | `sha256:b8a7517e88d627883243799e0be4e3abc13c4eadacec0f06b317a6da8e4dfbb9` |
| `tests/unit/operations/test_business_backup.py` | 3749 | `sha256:cc3ca4db23ab52aa693a0061abf11241cc66d82f1f813326d4b62c9da6dd6384` |
| `tests/unit/operations/test_content_queue.py` | 2517 | `sha256:4a6783075ff54fa45b73f27a19a64e7cb080a8e67ed2e3763073a81d62b37fcf` |
| `tests/unit/operations/test_offline_backup.py` | 27138 | `sha256:330f6f34f6eda5544049d490b50634fc937b318f767848f42e3a44fdf00ddd85` |
| `tests/unit/operations/test_pilot.py` | 2443 | `sha256:b91d175655c51915ea440a45edf9b5495021ecb5d2841fd2843d6673f101d3e3` |
| `tests/unit/operations/test_policy.py` | 8241 | `sha256:e705f0e998392756f9e67ebf8d9be597f902b7a71f96b06d0f7a853b704d300d` |
| `tests/unit/operations/test_runtime.py` | 2729 | `sha256:5e84acc68e25c14e19cbdc2efc8582a2e2aa56d9969958dda6f237340b12fb5a` |
| `tests/unit/orchestration/test_content_graph.py` | 920 | `sha256:f84be70bde8f798bced4fc074f847a3a0128e31250adad9ed4bc3f8c1ab7cc4f` |
| `tests/unit/orchestration/test_human_tasks.py` | 4559 | `sha256:b3d7345bce0d046304ff19663e3ad03457be1d0be89446183925cf1abd1e674c` |
| `tests/unit/orchestration/test_langgraph_adapter.py` | 858 | `sha256:4cd056ada9b9f2bda430421ad0e03f11564dcf7cd10e5873fd8f965b244102b8` |
| `tests/unit/orchestration/test_ports_and_replay.py` | 2314 | `sha256:e2ec048b8a1b839b9687ae7bb9d8fdeb77fdab04a5c54c16e7821929b97641d8` |
| `tests/unit/orchestration/test_postgres_human_tasks.py` | 4384 | `sha256:83a097252a2d7884af104d1bd7c058d1e9b015dda7f5cfbe1cfc57d2a286874d` |
| `tests/unit/orchestration/test_postgres_persistence.py` | 10879 | `sha256:3e07f5aa8f0e79a472bc12cb62ee179ea8bd161f7dce761d0d6f2b597ee35d50` |
| `tests/unit/orchestration/test_production_boundaries.py` | 4259 | `sha256:af13aeaf8b870894a29a0c76762d4534209766c926715d216a4783516fd697ab` |
| `tests/unit/orchestration/test_runtime.py` | 5427 | `sha256:c1c5d75b6a817c5134297e1a2946d6130a003654b6d0514a00edf4776c7d81fd` |
| `tests/unit/orchestration/test_state_lint.py` | 487 | `sha256:80d762651397987041ddead0a0b8f707d498151e180601bd6407e3069e26436a` |
| `tests/unit/orchestration/test_task_feedback_topology.py` | 1844 | `sha256:8e8a5f60b24c9d19ef6e4a176c39b24e4ff629fccd5e129d59e3601d2482c5f9` |
| `tests/unit/platform_adapter/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/platform_adapter/test_browser_identity.py` | 5625 | `sha256:55796f1f27bfb9eddd45dae3c5599ea270e0d5f7c48a1284942e25810818278a` |
| `tests/unit/platform_adapter/test_browser_launch_handoff.py` | 2118 | `sha256:d150936e0b2106fb10a7065a5959ee8f8d1fed6fa78884645b6138252566e104` |
| `tests/unit/platform_adapter/test_browser_operator.py` | 13614 | `sha256:937b3e2d6486d6263135a9b396ffdc052d821c66c9d0fb67940d9830dc9d2ca2` |
| `tests/unit/platform_adapter/test_browser_recovery.py` | 6051 | `sha256:844594c9a43205068db50b58e412e78c1b72883122e0c69bbdd28194547cd446` |
| `tests/unit/platform_adapter/test_browser_reservations.py` | 10654 | `sha256:2c23e1396c6d70a7ef87c95ce3c81a1407bf95910322810d974924e11ec00cd1` |
| `tests/unit/platform_adapter/test_browser_visibility.py` | 3269 | `sha256:93ee68ce4800571596bd8149200c3b01c83c6bfec474607f8a41884798fb6256` |
| `tests/unit/platform_adapter/test_delivery_bridge.py` | 23781 | `sha256:591958d266bd3db3e0131707becd8ebb11f4da3493e611ff4a03654f29dc3f65` |
| `tests/unit/platform_adapter/test_fake_official_server.py` | 6230 | `sha256:71e3ec9b6bb8eaf9ce1170635468a121b7577a6f1cfb0e23ea56fcade58bf8f2` |
| `tests/unit/platform_adapter/test_publish_receipts.py` | 3743 | `sha256:614da218aed5a202ec55c3eaaebb9ff67459ee9eedd9e9f78cf5b675ec4046e6` |
| `tests/unit/policy/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/policy/test_expiry.py` | 3170 | `sha256:726508c25f3b5d7a537593a5f06dc4b0117120fcf67c4c90d331d705c336dd1e` |
| `tests/unit/policy/test_gate.py` | 4861 | `sha256:01c49e6d8c21730ac0e34d796bfeee27edbed25e412da9280f6ab111314eb03a` |
| `tests/unit/production/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/production/test_region_rules.py` | 5890 | `sha256:4be3dfad092dd1d73caffa7aac72c75987a9309e70b0c6554c635d13cd1c4503` |
| `tests/unit/production/test_terminology.py` | 6424 | `sha256:679fa3f9d88821300b68bff80ebe5d079e84bf8e7dcc362943877b67c4674f61` |
| `tests/unit/production/test_variant_draft.py` | 4576 | `sha256:b5955662b94bece900ec75a9ea667acec24b2dd7fe22e493ea98d3f8f0596f2e` |
| `tests/unit/provenance/test_rights.py` | 9016 | `sha256:7eefc3b18582b0d0080a1242189e7d3fdf80ab8dc9cc2c5dad84b1643dfbbfb8` |
| `tests/unit/provenance/test_rights_guard.py` | 7698 | `sha256:7ac966ceb7e304b2373c4a2958532101c467b1faf68631d27e29dff91d6a4463` |
| `tests/unit/provenance/test_source.py` | 7354 | `sha256:104c06219bd0d7852e0d2f2cfe0af70234acd0c32e38d0c60f3bdcbb4a33e37b` |
| `tests/unit/qa/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/qa/test_advanced.py` | 4414 | `sha256:659e018deae2b936c1cb786d9aca0575a7888644ba1c827199de9a50946a5ffb` |
| `tests/unit/qa/test_container_runner.py` | 3634 | `sha256:11774cad0187f89d2d93063ac40d128a888ea0eee8502085c34f2a6cf19dab2a` |
| `tests/unit/qa/test_cross_locale.py` | 5762 | `sha256:0b937567a39ca66ac380e753e0b5097de896fe37b071857103a7aa66ad3799e6` |
| `tests/unit/qa/test_sandbox.py` | 4606 | `sha256:0a58ac0d2a4b06e06946a41bb9d028874fd9f3950ad7d1fa449c676bb31b0819` |
| `tests/unit/qa/test_service.py` | 6319 | `sha256:bd37e96f227fd03f734f910cb21c2a3fe231d9711ebc4e69a1b4e87adf1c97d6` |
| `tests/unit/scheduler/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/scheduler/test_service.py` | 3840 | `sha256:1cfcc5c3fdc202848def24af74105cefb4cae6277f456922df3d1953355a8542` |
| `tests/unit/support/test_automatic_reply_store.py` | 4318 | `sha256:a350e67da8a628ea68c60f5b0311ac8e0b6b4462c16bf99988c18511dc3203f5` |
| `tests/unit/support/test_handoff.py` | 8760 | `sha256:4443c276eb153a31317dd60612b98cff18245ea1e1b7015059dfe191b7670d93` |
| `tests/unit/support/test_inbox_service.py` | 2359 | `sha256:3567220ba5fdd78fb9d42acca784026dc53d8a9f3f787712d33ade466d65cae7` |
| `tests/unit/support/test_thread_context.py` | 5604 | `sha256:f35e30ba2825ab8a852db317d11812763fde9a68f40b8aa0af19ebcc5ad52358` |
| `tests/unit/support/test_xhs_inbox_import.py` | 2849 | `sha256:260e37499e407faf4cd51dabe6a33085a178026603a33941eda9835951b7cbce` |
| `tests/unit/test_browser_capabilities.py` | 6531 | `sha256:d17d0b08b0e71eda01d8735e53be72f6a9db3378a53dd6d869e29cd3c5f168e8` |
| `tests/unit/test_browser_reply_store.py` | 2071 | `sha256:62819e16a59811a9c5a4a94dabb64f5af9a34bbcb217647c5ccbc644d0110c05` |
| `tests/unit/test_comment_worker_diagnostics.py` | 797 | `sha256:633bbf3995310edb749026392f75db63002681c7dca283d91b15058c6ba83b45` |
| `tests/unit/test_console_provider.py` | 3023 | `sha256:98f43a14ad89eef8a37ca738fa4437e5f3c9c4ff1e54775b2cc48034b17a9c5c` |
| `tests/unit/test_douyin_comments.py` | 2267 | `sha256:9c709cfa811f68ba928589760a50b5cfade1367ce5ef20ea6c4a0da5a01b88f1` |
| `tests/unit/test_found_009_testkit.py` | 1859 | `sha256:08a9817d07d43037398fe447717a51a7956004dbb77ede3d86c53ab75a9cf717` |
| `tests/unit/test_found_010_platform_registry.py` | 1433 | `sha256:aa39396db54dbf2327f768a738d9c484cfe3a9f06275c23df0d769d62504cb5a` |
| `tests/unit/test_local_demo_generator.py` | 452 | `sha256:03399cd990e1304cef74c04d173f60d7c27295fe60a1d16fc5751d4bb79e467d` |
| `tests/unit/test_local_reply_generator.py` | 1935 | `sha256:e80df42108f6d699905b400a258a0ff2d5e9d455b4ef500d5923adcc5e1950d9` |
| `tests/unit/test_local_storage.py` | 14790 | `sha256:f729a677639a4573752398bdf905518a5cfdefb63023c87c0b2710ee20dcac8d` |
| `tests/unit/test_platform_routing.py` | 2413 | `sha256:c420ba1764c23d4d52742cb0117e5896964609e47b60677721e000e9a4145f3a` |
| `tests/unit/topic/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/topic/test_brief.py` | 11826 | `sha256:34f0f2db830db78af6618a36e5685c8926a685d56251e870c8c479257f18539b` |
| `tests/unit/topic/test_calendar.py` | 5723 | `sha256:2dc90de7a09aa2a8dec861998f3b6edeffe6a7cd8794f9a64d9e2e8e14b15abf` |
| `tests/unit/topic/test_evaluation.py` | 9623 | `sha256:677c90fcda999456e5758014c987cf8abeabe18ba71b00158e1da39044e20186` |
| `tests/unit/topic/test_grounding.py` | 16481 | `sha256:0c125bcb5e8eb8975633b5b3376a73450a67d28a778e53bf675c38bedf94ac74` |
| `tests/unit/topic/test_opportunity.py` | 10125 | `sha256:ef51933c97b4d53e70c206811cf3979f44ab4053298a41539944bfa407fe2806` |
| `tests/unit/topic/test_pool.py` | 11600 | `sha256:0906ca67d92bfffcbd8e68ee155b280996ff0055848d97eb60255a8fcf8f73f5` |
| `tests/unit/topic/test_service.py` | 3947 | `sha256:0c08b5c7977eda3f095b76cc126391f3a99c84410e76d4b4d2cd828b33a46ad5` |
| `tests/unit/topic/test_signal_import.py` | 5444 | `sha256:297f8e9598a3fcf986a74e97fdbfc4541c6e3e5291e775c011212e12c3cbd8b8` |
| `tests/unit/topic/test_state_machine.py` | 5023 | `sha256:83bfcebf4c3e037dfe5c1b6d318a6a1f3917817693864e0b197ff736d7c3eca1` |
| `tests/unit/workflow/__init__.py` | 0 | `sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `tests/unit/workflow/test_dispatcher.py` | 3542 | `sha256:f10fc6502fadb993cfcaa374e149d1290c8a5be8af824653b0d0ed606195b7c9` |
| `tests/unit/workflow/test_service.py` | 4549 | `sha256:1dc3b3af3ceff98c5abaaa66856ba43a3c87a82a0a4e7001001e8d93abb55015` |
| `tests/visual/workspace-baselines/desktop-accounts.png` | 93225 | `sha256:c87db668084d083adbeb26616bc4aba60398324eee1d514082bb7394ef3f0400` |
| `tests/visual/workspace-baselines/desktop-conflict.png` | 152352 | `sha256:ff1a5157beaa7edf53bd1b9814a5375766310cd5a2931f5120c80cf782eeb752` |
| `tests/visual/workspace-baselines/desktop-content.png` | 147112 | `sha256:f84fe853b45727ab45e3492621fe39549642d98fec71e4f2247bc618898cb2ee` |
| `tests/visual/workspace-baselines/desktop-editor.png` | 61433 | `sha256:290a5a04713047dc1c2448c4f1b1c4532d7522caf1eec4c4aafb6d8cd96d4e23` |
| `tests/visual/workspace-baselines/desktop-generator.png` | 140943 | `sha256:cafa2ca8dce3f8e1f1376917743460aad4c9bb5a7a9d33b5beb17d1607476c19` |
| `tests/visual/workspace-baselines/desktop-inbox.png` | 69300 | `sha256:c46ef919bfc621e9c0a82e3e1851f773525c5bc10534193f219fd035e4f4d953` |
| `tests/visual/workspace-baselines/desktop-load-error.png` | 51913 | `sha256:fc3f416b4a1e1b49feb9476752eb7c2f88f391674f50c5dc6f4dc3f7748e6366` |
| `tests/visual/workspace-baselines/desktop-overview.png` | 79353 | `sha256:94956d0cea947a3e5f060df695500658748136d2b32fcb2228c5b5a3ea438041` |
| `tests/visual/workspace-baselines/desktop-publishing.png` | 83540 | `sha256:d5f8be7b4eca7df434e2f08e77616171f844aaf6f5f1b7c5d0a548f32fdaa115` |
| `tests/visual/workspace-baselines/desktop-review.png` | 103262 | `sha256:ae0aa0a7417f6537385b099ebeeab72d744ac0589c8df3fb1894064c60b212c8` |
| `tests/visual/workspace-baselines/desktop-settings.png` | 91821 | `sha256:f2e14833df495c435030587a5368881cf7b62aa68130acd927f41fc605a41fa6` |
| `tests/visual/workspace-baselines/desktop-tasks.png` | 48184 | `sha256:e8dfb0214f889dfa93c52da6ed6f17713b5c666bfb99c44c7cb168996855845b` |
| `tests/visual/workspace-baselines/manifest.json` | 4499 | `sha256:8b789a90eabc8d807e0ea9093b0933a9af916ba977fe81d24866fd596ca411a2` |
| `tests/visual/workspace-baselines/mobile-accounts.png` | 35521 | `sha256:a2735bbc3addc1fa44a622bb5c8be81ea1ac94f58773e449136cf103ae204859` |
| `tests/visual/workspace-baselines/mobile-conflict.png` | 56838 | `sha256:3a9e60d43da368d6637a88080cdb019495c27d60c7776c257cbae639014bdf7f` |
| `tests/visual/workspace-baselines/mobile-content.png` | 55327 | `sha256:c8a0da28be72631c5ef973ce6f7cdb7e4eb13b445c2bbf7687d9ded115155304` |
| `tests/visual/workspace-baselines/mobile-editor.png` | 28687 | `sha256:3d8c8d2f8c60624df59050e78ae31f1c70422ff0ce81dac4dc727ea5ce00fe89` |
| `tests/visual/workspace-baselines/mobile-generator.png` | 39093 | `sha256:9b86db4bd4ff9544eb9040148bd564ee42e36f53af7aa683feb5918f82ca34f1` |
| `tests/visual/workspace-baselines/mobile-inbox.png` | 34734 | `sha256:c6293c992877949593b61aa3f064e3edaf3bd475e93ed8cb2344beebe0c37adb` |
| `tests/visual/workspace-baselines/mobile-load-error.png` | 35519 | `sha256:cbcbaed2174bdc093dfd3109e53b6bbad77d32d062f66e2e568ce483828c5f1d` |
| `tests/visual/workspace-baselines/mobile-overview.png` | 40335 | `sha256:8ff6ef91e5a19265c0f821546739583934545078b747d8e45a7dd875213a39fd` |
| `tests/visual/workspace-baselines/mobile-publishing.png` | 44675 | `sha256:e388603fd2256479993927bb12f08ec0359a95b6dda260c55cf2d788ef7be4b1` |
| `tests/visual/workspace-baselines/mobile-review.png` | 26701 | `sha256:689777c1b3f150ebf670d6ea6c03325270bf23685848dc5b8ab7732f0142194b` |
| `tests/visual/workspace-baselines/mobile-settings.png` | 31564 | `sha256:0d1f7f3168c2626ffbf49762121e0b630ba938bf495a498028085af944d5b9d4` |
| `tests/visual/workspace-baselines/mobile-tasks.png` | 27794 | `sha256:7714c3cf8cd5cfc9f15665f5d13b23ed9a03fc5d889a855534f41a66e35e5644` |
