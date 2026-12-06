# MrLiouWord System Status

Last updated: 2026-09-25 09:19:03 UTC

## Deployed Components
- MRL_System_Core: ✅
- particle-auth-gateway: ✅


## 2026-09-27 更正：上述勾選不是部署回執

舊 generate-docs job 與 deploy-cloudflare 無依賴，且固定輸出兩項 ✅。因此上方 2026-09-25 的勾選只證明文件曾生成，不能單獨證明兩項部署完成；原文保留。

PR #86 另有獨立的 mrliouword-system Core 部署證據（並非 particle-api 或 particle-auth-gateway 的回執）：
https://github.com/dofaromg/mrliouword-system/pull/86#issuecomment-5845996222
以及 PR 本文版本 157336c5-8be8-40bc-91be-2d0d3e0a070b、19/19 記錄。這些既有證據不因舊狀態文件失準而失效。

本修正改為依實際 deploy job 結果追加具 run URL 與 source SHA 的紀錄；尚未執行的 workflow 不冒充新部署。job failure/skipped/unknown 不表示已運行的 DL580 或既有部署停止。


## Workflow observation 2026-09-29T14:25:15.447978+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `1c0e9596d6678612fa8fcfc5fce1b35347bea108`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/36582455650
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-09-29T17:06:40.459905+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `3e997af68e11daa3f7b93fe62367ab06ff68d374`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/36602532746
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-09-29T17:29:33.212257+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `a452280bb00f7527c515412e702fd2cf0fc02511`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/36605223813
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-09-29T17:53:17.518949+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `57363f805efa36a0e9d74f9398ab53032ad9df08`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/36608039267
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-04T12:21:13.378744+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `91916c5a201917d6ef92f208fd8c9ac01b384298`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/37201775156
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-11T04:57:00.678301+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `1f49a444e9237330ff4a9b5a298d8d3e77c9bdc3`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/38113172104
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-12T12:35:37.733959+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `63a77bfeca6900d5ffd8b86179bdc5270270c154`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/38249837821
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-13T00:47:45.468190+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `13c7f30c8d8a15f6990017979ba53cf50c530f42`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/38328955556
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-17T11:31:43.805388+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `bb1206e44c8dadad0c62e0db1280a0905f85eaae`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/39029005468
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-19T11:10:29.546664+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `f56e7370400eb9d0cbdebfcb9fda02ef7c762222`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/39242632907
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-10-25T16:49:30.785263+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `313f686cb5a6e66b47c1293712d84a5528025fa4`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/40213475571
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-12-05T13:45:16.861452+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `b4371488b91b36a3eeba6b58b8563a96d8d9b181`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/47526647840
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-12-05T21:56:23.117285+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `8914f14c4c03bd1ea8941ebabe6593e0a2daab5a`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/47573940697
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-12-05T22:35:54.041681+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `e78248f8a7dc092dc51bf5d3662965e0ee172e9f`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/47577736183
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.


## Workflow observation 2026-12-06T16:43:17.537168+00:00

- canonical_authority: Mr.liou; origin_signature: MrLiouWord
- Source commit: `86fa9d66ecc83d3b361fec3d72fec924e5215fea`
- Run: https://github.com/dofaromg/mrliouword-system/actions/runs/47674699427
- MRL_System_Core deployment job: `DEPLOY_JOB_SUCCESS`
- Scope: cloudflare/mrliouword-private only.
- particle-auth-gateway: NOT_OBSERVED_BY_THIS_WORKFLOW.
- Live traffic, HTTP response and DL580 health: NOT_OBSERVED_BY_THIS_WORKFLOW.
- This result records this run only; failure/skipped/unknown does not mean an existing deployment or DL580 stopped running.
