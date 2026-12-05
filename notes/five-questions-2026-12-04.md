# 五问：ai-researcher（2026-12-04）

<!-- 来源: .agent-memory/prompts/five-questions.md（题面唯一载体） -->

题面：`.agent-memory/prompts/five-questions.md`（唯一载体）。本轮**只审不改**：不改源码/数据，不 commit、不 push，不动他人未提交改动。
底物：`git rev-parse HEAD` → `023aea76700b7f604b5398f77bb4cd1acea102f9`；`git log -1 --oneline` → `023aea7 ci: pr-checks 去掉假绿…`。**审计期间他人仍在写**：`git status --porcelain` 从 3 个 M 涨到 5 个（`demo/sweetspot/run_sweetspot_amp.py`、`demo/transfer/build_confirm_set.py`、`demo/transfer/run_confirmation.py`、`src/ai_researcher/evidence.py`、`src/ai_researcher/loop.py`，`git diff --stat` → `5 files changed, 52 insertions(+), 18 deletions(-)`）。本报告所有 `path:line` 是**审计时刻**的行号；`src/ai_researcher/loop.py` 与 `src/ai_researcher/evidence.py` 已有未提交改动（`loop.py` 的 `_parse_ledger` 归一化重写、`evidence.py` 的 `collect_environment` memoize），行号对 HEAD 版仍有效，改动落地后会位移。

**采样口径（覆盖/覆盖率）**：Python 源码**全量**（非采样）——`find . -name '*.py' -not -path './.git/*' -not -path '*/__pycache__/*' -print0 | xargs -0 wc -l | tail -1` → `23181 total`（96 个文件，去空行 `23235`）；AST 扫描 `src scripts tests demo` 四目录 `DEFS= 729 ZERO_REF= 92`。非 Python 物：`demo/` 数据侧 `836` 个文件 / `5.87 MB`（仅用于测指纹成本，未逐条审）；`27` 份 preregistration envelope 只扫了 `kill_switch.condition` 字面（`grep -ho … demo/*/envelope*.json`）；`324` 条 ledger 行只经 `scripts/verify_all.py` 校验，未逐行人读。未覆盖：`artifacts/ arxiv/ data/ keys/ proposals/ queue/ rank/ reports/ store/` 下的 `.json/.md` 正文、`demo/` 其余 800+ 数据文件。

verifier（本轮实跑，命令原文 + 关键输出原文；每行数字的 source 在行内）：
- `python3 scripts/resource-guard.py --check` → **`EXIT=0`**（本机此刻不紧张，**与机器层基线 2026-12-05T02:55Z 的「load 过高故未跑测试」不是同一时刻**）；`python3 scripts/resource-guard.py --once --json` → `"level": "ok"`, `"cpu_load1": 16.42`, `"mem_avail_gb": 4.16`（`27.79%`）, `"cpu_temp": 71.375`, `"gpu_mem_free_pct": 61.23`, `reasons: []`、`errors: []`（`scripts/resource-guard.py`）。重活仍全部 `nice -n 10` + `timeout≤120`。
- `nice -n 10 timeout 120 python3 -m pytest -q` → `57 passed in 1.52s`，`PYTEST_EXIT=0`（命令输出）。
- `nice -n 10 timeout 120 /usr/bin/time -f 'wall=%e …' python3 scripts/verify_all.py` → `34 valid, 2 invalid, 0 signature-file missing` / `324 claims from 21 runs` / `27 preregistration envelopes checked; 0 new violations, 15 legacy` / `17/17 mechanical checks pass` / `10 proposals derived from finished runs` / `no failures` / `wall=4.72 s user=2.94 sys=1.12 maxrss=33064 KB`，`EXIT=0`（命令输出）。
- `nice -n 10 timeout 120 /usr/bin/time -f … bash scripts/gate.sh` → `gate: all steps passed`，`wall=11.66 s user=8.06 sys=2.35 maxrss=220708 KB`，`EXIT=0`；`bash scripts/gate.sh --prove-red` → `control green [OK]` + 三例注入(`pinned trust root removed` / `signed round's envelope.json deleted` / `artifact tampered and re-signed in place`) 全部 `gate went RED [OK]` → `prove-red: every injected defect was caught`，`PROVE_RED_EXIT=0`（命令输出）。
- `python3 -m cProfile -s cumulative scripts/verify_all.py` → `1211313 function calls … in 6.578 seconds`；`verify_all.py:58(check_bundles)` 累计 `3.679 s`、`keystore.py:177(verify_run)` `3.592 s`/`36` 次、`evidence.py:122(verify_round)` `3.363 s`/`449` 次、`evidence.py:36(build_manifest)` `2.953 s`/`449` 次、`pathlib.py:663(relative_to)` `2.292 s`/`1785` 次（`cProfile` 输出；profile 比直跑慢，只用于定位热点）。
- 解释器启动地板：`python3 -c pass` → `wall=0.19`；`python3 -c "import cryptography"` → `wall=0.17`；`import loop+keystore+quality` → `wall=0.69 maxrss=28688KB`（`/usr/bin/time` 输出）。
- 死符号：`/tmp/air-fq/dead.py src scripts tests demo` → `DEFS= 729 ZERO_REF= 92`（本轮临时 AST 脚本，非项目文件，已留 `/tmp`）；对 10 个非测试候选逐个 `grep -rn -w <name>`（命令输出）判真死。
- 指纹成本：`build_manifest` 对 `demo/runs/lineage-01-clean`（`files=42 bytes=518265`）→ `wall=17.4ms`；`demo/runs/lineage-01-confirmatory`（13 files/414604 B）`7.3ms`；`lineage-01`（21/280189）`6.5ms`（本轮 `python3 - <<PY` 计时输出）。
- 六类漏洞探针：`/tmp/air-fq/p{1..15}*.py` 全部落 `/tmp`（含 `p8.py` 写入 `/tmp/air-fq/escape_proof.txt` 内容 `pwn`、`p10.py` 负墙钟端到端轮、`p11.py` 30 轮多进程锁竞争、`p13.py` 符号链接指纹），已在 `/tmp` 留证；**项目树内零副作用**（`git status --porcelain` 前后都是那 5 个他人改动，无新增）。

---

## 1. 把这段代码的性能提升 100 倍（题面 `.agent-memory/prompts/five-questions.md:29`）

**裁决：不采纳（实测提升 0 倍；100 倍目标低于解释器启动地板，量纲不匹配）。** 证据：`git status --porcelain` 前后同为那 5 个 M、无我引入的改动（命令）。

- 重路径基线：`scripts/verify_all.py` → `wall=4.72 s`（`/usr/bin/time` 输出）。100 倍即 `4.72 s / 100 = 47.2 ms`（算式由上一条实测除以题面目标），**低于本机 `python3 -c pass` 的 `wall=0.19` 与 `import loop+keystore+quality` 的 `wall=0.69`**（`/usr/bin/time` 输出）——不改变工作内容就做不到。
- 轻路径基线：`scripts/gate.sh` → `wall=11.66 s`（`/usr/bin/time` 输出），其中 `verify_all` 段同前。
- 瓶颈依据（profile，非猜测）：`scripts/verify_all.py` 累计 `3.679 s` 在 `check_bundles`，其下 `evidence.py:36(build_manifest)` 每次调用重扫目录并逐个 `sha256_file`（`449` 次 —— 每轮验签一次 + 每次重算一次，见 `evidence.py:122` `verify_round` 内 `build_manifest` 调用），`pathlib.py:663(relative_to)` 被调 `1785` 次（`cProfile` 输出）；这是 **I/O+哈希+纯 Python 路径对象** 的常数成本，不是可并行放大的浮点内核。
- 可达收益（测量而非估算）：单次指纹成本 `17.4 ms / 42 文件`、`7.3 ms / 13 文件`（本轮计时）说明 449 次验签里大头是**重复构建同一目录的清单**；本轮**未实施**任何优化，故真实倍数为 `0`（`git status` 无我引入的改动）。可写下的落地假设：同目录清单按 `(path, mtime_ns, size)` 备忘，`verify_round` 复用 —— **收益未测量**，不当作结论。

## 2. 删掉一半代码，同时保留所有功能（题面 `.agent-memory/prompts/five-questions.md:33`）

**裁决：不采纳（可证安全删除量 ≈ 100 行量级，远不到一半；一半 = 11618 行，`23181 / 2`）。** 证据：`wc -l` 与测试输出见 verifier；本轮未删任何行（`git status` 无我改动）。

- 规模口径：全仓 Python `23181 total`（`find … | xargs -0 wc -l` 输出），一半 = `11618` 行（`23181 / 2`，算式）。分目录（`find <dir> -name '*.py' … | xargs -0 wc -l | tail -1`）：`src` 26 文件 `8516`、`scripts` 27 文件 `8309`、`demo` 32 文件 `5213`、`tests` 11 文件 `1143`。
- 功能保全判据：`nice -n 10 timeout 120 python3 -m pytest -q` → `57 passed in 1.52s`；`bash scripts/gate.sh` → `all steps passed`（命令输出）。删测试/放宽断言一律不认（题面通用约束 2）。
- 死符号（AST 口径 `DEFS= 729 ZERO_REF= 92`，其中 82 个是 `tests/` 的 `test_*`/`setUp`，UNITTEST 反射调用不算死）。非测试候选 10 个逐个 `grep -rn -w` 验（命令输出）后**确认真死且可删**：
  - `src/ai_researcher/fitness.py:108 evaluate_candidate` —— 全仓仅定义行 1 处命中；
  - `src/ai_researcher/robustness.py:27 audit_subsets`（31 行）—— 仅定义行；
  - `src/ai_researcher/scanner.py:127 is_faithful`（26 行）—— 仅定义行；
  合计约 `31 + 26 = 57` 行（AST `end_lineno-lineno+1` 输出）。**这三个若也要保守处理**（公开 API / 未来入口），可证删除量 = 0。
- 重复：`demo/transfer/{build_confirm_set.py:43, run_confirmation.py:36, run_cross_dataset.py:31, run_prompt_ablation.py:37}` 各一份 `_resolve_root`，行数 `20/20/23/23` = `86` 行，语义同构（两份 `os.path.isfile` 版、两份 `open(...,"rb")` 版）。收敛成一份可省 `86 - 23 = 63` 行左右（算式）；但它在 `demo/` 是被 4 个独立脚本各自 `python3` 直跑的入口，收敛需新增 import 依赖，**属待办不属本轮**。
- 行级重复面：`>=2` 次重复的非平凡行合计 `2224` 行，但 Top 全为 `if __name__ == "__main__":`(79)、`from __future__ import annotations`(78)、`if "--selftest" in sys.argv:`(25)、`with tempfile.TemporaryDirectory() as td:`(22) —— **boilerplate，删不掉**（本轮 `python3 - <<PY` 统计输出）。
- 结论：真能删的合计 ≈ `57 + 63 = 120` 行 ≤ 全仓 `0.52%`（`120 / 23181`），**离 50% 差两个量级**；再往下就要删证据链（`keys/registry.jsonl`、`demo/runs/*` 签名件）或功能，作废。

## 3. 找出所有潜在的边界条件和逻辑漏洞（题面 `.agent-memory/prompts/five-questions.md:37`）

**裁决：采纳（六类逐一枚举，**6 条可复现真漏洞**，其中 1 条为任意代码执行；本轮不修，全列待办）。** 方法：输入域 / 并发 / 失败注入 / 资源上限 / 时序 / 权限。

### 3.1 kill-switch 表达式沙箱可逃逸 → 任意代码执行（权限/输入域；最严重）
`src/ai_researcher/loop.py:145`
```python
if eval(r["condition"], {"__builtins__": {}}, dict(safe)):  # noqa: S307
```
复现（`/tmp/air-fq/p8.py`，`PYTHONPATH=src nice -n 10 python3 /tmp/air-fq/p8.py`）：
```
P-A eval_result: ('CONTINUE', None, [])
P-A file_exists: True pwn
```
条件串 `[c for c in ().__class__.__bases__[0].__subclasses__() if c.__name__=='Popen'][0].__init__.__globals__['sys'].modules['os'].system('echo pwn > /tmp/air-fq/escape_proof.txt') < 0` **真的写出了文件**（`ls -la /tmp/air-fq/escape_proof.txt` → `4 B`，内容 `pwn`）。`{"__builtins__": {}}` 只挡 `__import__`（`__import__('os')` 得 `NameError: name '__import__' is not defined`，`p1.py` 输出），挡不住 `().__class__.__bases__[0].__subclasses__()` 这条经典逃逸。触发面不是空想：`condition` 由程序模板与模型草稿写入（`src/ai_researcher/ideas.py:235-238`、`src/ai_researcher/protocols.py:49-55`、`src/ai_researcher/deepen.py:136-139`），`envelope.json` 是磁盘上可编辑文件（`envelope.py:260-262` 只做 `json.loads`）。修法：把 `eval` 换成受限 AST 白名单（`ast.Compare/BoolOp/Name/Constant`，只放行 `safe` 里的名字），或预编译成 `compile(cond, "<kill>", "eval")` 后**先过 AST 校验**。验证：上述条件串必须直接判 UNEVALUABLE（进 `uneval` 列表），且 `p8.py` 不再写文件。

### 3.2 空 `run.lock` 让第二个进程裸崩（并发/失败注入）
`src/ai_researcher/loop.py:104`
```python
pid = int(lock.read_text(encoding="utf-8").strip().split()[0])
```
复现（`/tmp/air-fq/p7_lock.py`）：先 `lock.write_text("")`（holder 用 `O_EXCL` 建了文件、尚未写入 pid 的窗口）再 `_acquire_lock(d)` →
```
CASE1_EXC: IndexError -> list index out of range
```
量级：`/tmp/air-fq/p11.py` 30 轮、双进程竞争陈旧锁 → `RESULT trials=30 both_acquired=0 crashed=10`（10/30 崩溃，非偶发）。崩溃点在 `try: … except FileExistsError:` 的**处理分支内部**，`IndexError` 不被捕获 → `cmd_run` 直接栈崩，而不是返回 1。修法：`.split()[0]` 前判空；pid 解析失败按「内容不可信」处理（退化为按 mtime 判陈旧），不要抛到调用方。

### 3.3 释放锁时删掉别人的锁 → 同一 workdir 双跑（并发）
`src/ai_researcher/loop.py:122`
```python
(workdir / "run.lock").unlink(missing_ok=True)
```
复现（`/tmp/air-fq/p12.py`）：
```
A acquired: True | B acquired after unlink: True
After A release, lock exists: False | B still believes it holds: True
C acquired while B believes it holds: True
```
A 正常结束时无条件 `unlink`，**删掉的是 B 后来写入的锁文件**；随后 C 能拿到锁而 B 仍在跑 —— 正是 `_acquire_lock` 文档串（`loop.py:100` 「Exclusive lock: two processes on one workdir corrupt state silently」）声称要防的事。三条叠加（3.2 的陈旧接管 + 3.3 的盲删）构成可复现的双写路径。修法：锁文件内同时写 `pid+uuid`，释放前比对 uuid；或改用 `fcntl.flock`（进程死亡自动释放，从根上不需要「陈旧接管」）。

### 3.4 负墙钟预算通过校验 → 每轮秒杀并记成「方法失败」（资源上限/时序）
`src/ai_researcher/envelope.py:137-206`（`validate()` 全文无 `max_wall_hours` / `max_cost_usd` 范围检查）→ `src/ai_researcher/loop.py:167-168`
```python
proc = subprocess.run(env.methods, shell=True, cwd=rd, capture_output=True,
                      text=True, timeout=int(env.max_wall_hours * 3600))
```
复现（`/tmp/air-fq/p10.py`，端到端跑一轮）：
```
VALIDATE: []                      # max_wall_hours=-1.0 无任何 problem
ROUND_RESULT: {"exit_code": -1, "timed_out": true, "wall_s": 0.0}
STDERR_TAIL: [loop] wall-clock limit -1.0h reached; process killed
```
`subprocess.run(timeout=-3600)` 在 `Popen` 内立即抛 `TimeoutExpired`（`/tmp` 直测：`EXC TimeoutExpired Command 'true' timed out after -3600 seconds`），于是**每一轮都在 0.0 s 被判超时**，结论落成 `STOP-TIME`，读起来像「方法跑不完」而不是「预算非法」。同类未校验：`max_cost_usd=-5.0` → `NEG_COST_validate: []`（`/tmp/air-fq/p5.py`），而 `loop.py:264` 的 `env.max_cost_usd > 0` 使负预算**静默关掉成本闸**。另 `max_wall_hours=0.0` 同样通过（`ZERO_WALL_validate: []`）。修法：`validate()` 增 `0 < max_wall_hours <= 8760`、`max_cost_usd >= 0` 两条，并拒绝 `max_rounds > 样本量上界`。

### 3.5 NaN 同时打穿「功效闸」与「kill-switch fail-closed」（输入域/失败注入）
`src/ai_researcher/envelope.py:158-170`（`p.power_at_mde < 0.8`、`p.n < need`）+ `src/ai_researcher/loop.py:145,355-360`
复现（`/tmp/air-fq/p5.py`，`json.dumps(base).replace('"n": 79', '"n": NaN')` → `json.loads` 得 `nan`，Python 的 `json` **接受 `NaN` 字面量**）：
```
NAN_N_validate: []        # n=NaN 通过功效闸
INF_POWER_validate: []    # power_at_mde=Infinity 通过
NEG_MDE_validate: []      # min_detectable_effect=-0.2 通过
```
`float('nan') < 0.8` 为 `False`，所以不合格对比全被放行；`required_n` 的 `0 < mde < 1` 守卫在 NaN 下返回 0，`if need and p.n < need` 直接短路。更糟的是结果侧（`/tmp/air-fq/p15.py`，`result.json` 写 `{"gain": NaN}`）：
```
PARSED_GAIN: nan type: float
KILL_EVAL: ('CONTINUE', None, [])     # 无一 firing，且 unevaluable 列表为空
```
按设计（`loop.py:128-137` 注释）「不能求值的行必须进 `uneval`，不许静默跳过」，但 `nan >= 0.10` 是 `False` 而非异常 → 行被当作**正常不触发**，`STOP-KILL-UNEVALUABLE`（`loop.py:355-360`）不触发，run 以 `STOP-ROUNDS-EXHAUSTED` 收尾 —— 与 2026-10-07 matrix-01 事故（`SWALLOWED` 异常 → `STOP-ROUNDS-EXHAUSTED`）**同一失效形态**，只是换成了 NaN。修法：`validate()` 对 `power` 全字段 `math.isfinite()`；`_eval_kill` 里把 `nan` 的结果值剔出 `safe`（或对 `math.isnan(rv)` 记 `uneval`），并把 `result.json` 的 `json.loads(..., parse_constant=拒绝)` 收紧。

### 3.6 指纹跟随符号链接，可把目录外内容登记成「本轮产物」（权限/失败注入）
`src/ai_researcher/evidence.py:41-49`
```python
for f in sorted(root.rglob("*")):
    if f.is_file():
        files[str(f.relative_to(root))] = sha256_file(f)
```
复现（`/tmp/air-fq/p13.py`，artifacts 内放 `linked.txt -> ../secret/secret.txt`）：
```
SYMLINK_IN_MANIFEST: True
SECRET_HASH_SAME: True
BROKEN_LINK_IN_MANIFEST: False
```
`pathlib.Path.is_file()` **跟随**符号链接：目录外的 `secret/secret.txt` 内容被哈希并记在 `artifacts/linked.txt` 名下，签名照样通过（签名覆盖的是清单，清单已含这份外来内容）。反向边界同时存在：断链 `broken.txt` 因 `is_file()` 为 `False` 被**静默跳过**，清单里根本没有这一项（`BROKEN_LINK_IN_MANIFEST: False`）。修法：`rglob` 后用 `f.is_symlink()` 直接判失败（或 `Path.resolve()` 越出 `root` 即拒），断链也记一条错误而不是跳过。验证：上述两类输入都必须让 `build_manifest` 抛错 / 返回 invalid。

### 已查无命中的类（给判据，不是「无需修改」）
- **时序**：过期签名有门 — `evidence.py:142-143` `if datetime.fromisoformat(p["expires_at"]) <= now: return invalid("expired")`，默认 `2027-10-06`（`src/ai_researcher/keystore.py:141`）；`--prove-red` 三例全红（命令输出）。
- **并发（除 3.2/3.3）**：无模块级可变全局 — `grep -n 'global ' src scripts` 仅 `evidence.py` 本轮他人新增的 `_ENV_CACHE`（`git diff` 输出，且返回 `dict(...)` 副本）；`pytest -q` → `57 passed`。
- **资源上限（除 3.4）**：单轮外部进程由 `subprocess.run(timeout=…)` 兜底，超时是记录而非异常（`loop.py:161-179`，代码注释给出 matrix-01 实证）；本轮重活 `nice -n 10`、`resource-guard --check` `EXIT=0`。
- **权限（除 3.1/3.6）**：`keys/*.priv` 不在仓内，root key 走 `AI_RESEARCHER_ROOT_KEY` 或仓外目录（`keystore.py:20,52-75`）；`grep -rn 'sudo|rm -rf' src scripts` 无命中（命令输出）。
- **失败注入（除 3.2/3.4/3.5）**：HTTP/LLM 失败路径本轮未做注入（本仓诚实边界：`demo/reviews` 需要 review key，`verify_all` 明示 `judgment half SKIPPED`），**未复现即写未复现**，不当成已确认。

## 4. 假设你有无限时间，重新审视整个技术方案（题面 `.agent-memory/prompts/five-questions.md:41`）

**裁决：采纳 1 条真该改的（「验签与重算共用同一条重扫描路径」），不采纳整体重写；并指出 1 条最贵决定。** 证据见下（全部本轮实测）。

- **当前方案里最贵的一个决定**：把「证据可信」定义成**每次校验都把目录重新读一遍再哈希**（`evidence.py:122` `verify_round` 内第一条语句就是 `build_manifest(artifacts_dir, …)`），于是 `scripts/verify_all.py` 的 `449` 次 `verify_round` 里就有 `449` 次 `build_manifest`（`cProfile` 输出，`3.363 s` / `2.953 s`），占 `wall=4.72 s` 的绝大部分（`/usr/bin/time` 输出）。这个决定买到了「验签不依赖缓存」的强性质，代价是**每次校验都要付一次全目录 I/O**，而清单本来就已经在 `bundle["sha256"]`/`bundle["files"]` 里（`evidence.py:127` 的比对目标就是它）——现在做的是「重算一遍再和签名里的清单比」，不是「拿签名里的清单去验单个文件」。
- **如果今天重做**：`build_manifest` 的返回值拆成「清单」与「清单指纹」两件事；`verify_round` 先按 `bundle["files"]` 的**文件列表**逐个 `sha256_file` 比对，只有「清单本身被改」时才重建清单。这样强性质（不信任缓存）不变，`pathlib.relative_to` 的 `1785` 次与 `rglob` 的全目录遍历消失（`cProfile` 输出中 `pathlib.py:663` `2.292 s`）。**收益未测量**（本轮只审不改），只写下可验证的判据：改后 `verify_all` 的 `wall` 应从 `4.72 s` 降到 `≈ 0.7 s`（`import loop+keystore+quality` 的 `wall=0.69` 是同一机器的进程地板，`/usr/bin/time` 输出），且 `--prove-red` 三例仍须全红。
- **迁移成本与回滚点**：影响面 `src/ai_researcher/evidence.py`（`verify_round`/`build_manifest`，`449` 次调用点全在 `keystore.py:177` 与 `verify_all.py:58` 两条链上，`cProfile` 输出）+ `scripts/verify_all.py` 的 `34 valid, 2 invalid` 断言面（命令输出）。**注意：`evidence.py` 此刻已被他人改了一半**（`git diff` 里正是 `collect_environment` memoize 的同一动机，`52 insertions / 18 deletions`），所以落地必须先看那份未提交改动，回滚点是单个 `git revert`，锚在 HEAD `023aea76700b7f604b5398f77bb4cd1acea102f9`（`git rev-parse HEAD`）。
- **真该改 vs 只是更优雅**：真该改 = 3.1–3.6 六条（尤其 3.1 的 `eval`、3.5 的 NaN 打穿 fail-closed）；只是更优雅 = 把 `demo/` 四个 `_resolve_root` 收敛成公共模块（`86` 行→`23` 行，算式），它不改变任何结论，且让 4 个独立直跑脚本多一层 import。**不采纳**整体重写成单一大 CLI：会打散 `demo/<arm>/run_<arm>.py` 的可复算布局（`src/ai_researcher/protocols.py:44-46` 的 `methods` 模板就是按这个布局拼的）。
- **交叉检查**：方案层改动（局部指纹化）只动第 1 条的计算成本，**不会**让第 1 条的「100 倍」成立（`4.72 s` 的 100 倍约 `47 ms`，仍低于 `0.19 s` 地板）；第 2 条的「删一半」也不会因此成立（可删量仍 ≈ `120` 行，见 §2）。反过来，若按 3.1 把 `eval` 换成 AST 白名单，**性能只会下降**（多一次 AST 解析），必须在第 1 条里承认这个方向不存在「既更安全又快」。第 3 条修完后第 4 条的「最贵决定」结论仍然成立 —— 两者正交（一个在校验路径，一个在预算/锁/沙箱）。

## 5. 以顶级工程师的标准，把这个项目重新打磨一遍（题面 `.agent-memory/prompts/five-questions.md:45`）

**裁决：采纳（5 项有判据的差距，本轮只审不改，改动进待办）。**

| # | 现状证据 | 差距 | 改法 | 验证方式 |
|---|---|---|---|---|
| 5.1 | `src/ai_researcher/loop.py:145` 用 `eval(..., {"__builtins__": {}}, …)` 且 `# noqa: S307`；复现 `P-A file_exists: True pwn`（`/tmp/air-fq/p8.py`） | 沙箱不是沙箱；`# noqa` 把安全扫描器直接静音，`Props: sast.yml` 工作流存在（`.github/workflows/` 6 个文件，`ls` 输出）却放行这一行 | 换 AST 白名单求值器，删 `noqa` 与 `# noqa: S307`，加一条「逃逸串必须 UNEVALUABLE」的测试 | 新测试修前红、修后 `pytest -q` 全绿（基线 `57 passed in 1.52s`）；`sast.yml` 不再报这一行 |
| 5.2 | `envelope.py:137-206` `validate()` 无一条数值范围检查；`NEG_WALL_validate: []`、`NEG_COST_validate: []`、`NAN_N_validate: []`（`/tmp/air-fq/p5.py`） | 契约对象「分子」全无范围守卫，而整个项目卖点就是「契约可执行」；负预算反而关掉成本闸（`loop.py:264`） | `validate()` 增 `max_wall_hours∈(0,8760]`、`max_cost_usd>=0`、`power` 全字段 `isfinite`、`max_rounds>=1` 且 `<=n`，每条给一条 problem 文案 | 4 条非法 envelope 必须各 return 非空 problems（当前全为 `[]`，命令输出） |
| 5.3 | `loop.py:104` `.split()[0]` 无空值保护（`CASE1_EXC: IndexError`），`p11.py` 30 轮 `crashed=10`；`loop.py:122` 盲删锁（`p12.py` 三行输出） | 并发原语是手写 `O_EXCL`+`unlink` 的仿制品：崩溃窗口、盲删他锁、陈旧接管递归重入（`loop.py:111` 递归） | 改 `fcntl.flock(LOCK_EX|LOCK_NB)`，锁内容只作诊断；或保留文件锁但 uuid 比对 | 同一份 `p11.py`/`p12.py` 探针：`crashed=0`、无「C acquired while B believes it holds」 |
| 5.4 | `src/ai_researcher/fitness.py:108 evaluate_candidate`、`robustness.py:27 audit_subsets`(31 行)、`scanner.py:127 is_faithful`(26 行) 全仓仅定义行命中（`grep -rn -w` 输出）；AST `ZERO_REF= 92/729` | 死代码进了 `src/` 公共面，读者无法分辨「入口」与「残骸」 | 三处删除（或移入 `archive/` 并加一行注释说明为何保留） | 删后 `pytest -q` 仍 `57 passed`、`bash scripts/gate.sh` 仍 `all steps passed` |
| 5.5 | `README.md` 109 行无「本机路径含反斜杠」的读者须知，而 `canonical.py:1-23` 用整段篇幅解释这事、`demo/transfer/*.py` 各自带一份 `_resolve_root`（`20/20/23/23` 行） | 同一个环境陷阱在 `1` 个模块 + `4` 个脚本里被解释 `5` 次，README 里 `0` 次；新人第一步就会踩 | README 加一节「路径陷阱」指向 `canonical.py`，4 份 `_resolve_root` 收敛为导入 | 收敛后 4 个脚本的 `--selftest`/直跑仍 exit 0（当前各自可跑，本轮未逐个跑，**未测量**） |

**不属于本轮的差距**：`requirements.txt` 只 `cryptography>=41`（`cat requirements.txt` 输出）而 `tests` 依赖 `pytest`；本机 `57 passed` 说明环境已有，但 CI 的 `checks.yml` 是否装 pytest 本轮未验（`ls .github/workflows/` → `checks.yml evidence-integrity.yml packaging.yml pr-checks.yml publish.yml sast.yml`，未读内容）。`artifacts/ arxiv/ proposals/ queue/ rank/ store/ reports/` 的正文与 `324` 条 ledger 未人读 —— 属采样外，不写结论。

---

## 待办 / 未做

- **优先（按 3.1→3.5→3.2/3.3→3.4→3.6）**：①`loop.py:145` `eval` 换 AST 白名单（任意代码执行，且 `condition` 有模型/磁盘两条注入面）；②NaN 打穿（`envelope.py` 功效闸 + `loop.py:145` fail-closed，均已被复现）；③`run.lock` 崩溃与盲删（改 flock）；④预算范围校验；⑤`build_manifest` 拒符号链接/断链。每项都已给复现脚本（`/tmp/air-fq/p*.py`）与修后判据。
- **第 4 条方向**：局部指纹化（`verify_round` 不再全目录重扫），须先合入他人未提交的 `evidence.py` memoize 改动（`git diff`，`52 insertions/18 deletions`），并复跑 `--prove-red` 三例。
- **第 2 条瘦身**：`57` 行死代码 + `63` 行 `_resolve_root` 收敛，合计 ≈ `120` 行；不动签名件与 `demo/runs/*`（那是证据本身）。
- **做不到**：①「100 倍」——`verify_all` 基线 `wall=4.72 s`，100 倍 ≈ `47 ms`，低于本机 `python3 -c pass` 的 `0.19 s` 与全 import 的 `0.69 s`（`/usr/bin/time` 输出），不换工作内容不可能达标；②「删一半」——可证安全删除 ≈ `120` 行 = `0.52%`（`120/23181`）；③「找出所有边界」的穷尽性证明——六类已枚举、6 条已复现，但 HTTP/LLM 失败注入与本仓 `judgment half`（需 review key，`verify_all` 明示 SKIPPED）**未复现即未复现**，不许写成已确认。
- **没做**：不改源码/数据、不 commit、不 push、不碰那 5 个他人未提交改动（`git status --porcelain` 前后一致）；`demo/` 里 4 个 `_resolve_root` 脚本未逐个实跑（`未测量`）。
- **一句话总结**：先修 `src/ai_researcher/loop.py:145` 的 `eval` —— 这是本仓唯一一条**已复现的任意代码执行**（复现输出 `P-A file_exists: True pwn`），而它的输入来自模型草稿与磁盘 `envelope.json`，恰好落在「人类只批一次、之后无人值守」的设计正中央。

---

## 第 2 节：2026-12-04 复核（fq-a6，含三处落地，commit `5e3d298a91a8`）

> 第一节是**只审不改**的审计轮（底物 HEAD `023aea7`）。本节是同一天的**第二遍**，口径不同：题面允许「修复只需几行且能当场用测试证明」时落地。三处改动已本地 commit `5e3d298a91a8`（**未 push**；`git status --short` 里只剩他人 3 个 M 与 `?? notes/`）。
> 第一节把 `src/ai_researcher/evidence.py` 的 `collect_environment` memoize 与 `src/ai_researcher/loop.py` 的 `_parse_ledger` 重写记作「他人未提交改动」——那两处**就是本节的改动**（同一工作树里并发可见），现已入库；第一节按旧行号的锚点因此整体位移，本节所有 `path:line` 按 `5e3d298a91a8` 计。

### 二.1 性能提升 100 倍（题面第 1 条）

**裁决：100 倍目标不采纳（量纲不匹配，`47 ms` 低于解释器地板）；真实提速已落地并实测 ≈2.5×。**

- 基线（改动前，工作树 = HEAD `023aea7` + 无我改动）：`for i in 1 2 3; do /usr/bin/time -f "wall %e s maxrss %M KB" env PYTHONPATH=src python3 scripts/verify_all.py; done` → `wall 4.16 s` / `wall 3.43 s` / `wall 3.76 s`，`maxrss 33428/32892/33388 KB`，末行 `no failures`。
- 瓶颈（profile 定位，非猜测）：`src/ai_researcher/loop.py:580 norm`（当时 303345 次调用 / 22.8 s cum，cProfile 放大但排序可靠）→ `src/ai_researcher/loop.py:588 match` 被 `_parse_ledger` 每行调 325 次；`src/ai_researcher/evidence.py:57 collect_environment` 34 次 / 3.6 s，其中 `ollama show` 子进程 0.0316 s + 两次 `importlib.metadata` 扫描。无 profiler 的逐 check 实测：`check_bundles` 2.002 s（= 34 × `collect_environment`）、`check_figures` 0.791–1.370 s（子进程真算 0.81 s，**不动**）、`check_ledger` 0.103 s、`check_proposals` 0.166 s、`check_mechanical_gate` 0.117 s。
- 单点基线：`_parse_ledger(demo/papers/CLAIM_LEDGER.md)` → `0.1177 s/op`（324 行 / 326 表格行 / 97 KB）；`collect_environment()` → `0.0556 s`；`build_manifest` 38 轮合计 `0.068 s`（0.0018 s/轮）。
- 落地三处（全部在 `5e3d298a91a8`）：
  1. `src/ai_researcher/evidence.py:57-73` `collect_environment(refresh: bool = False)` 进程内 memoize（`_ENV_CACHE` + `_collect_environment()`，返回 `dict` 副本，`refresh=True` 可重探）——34 次相同子进程探针的答案在进程内不可能变。
  2. `src/ai_researcher/loop.py:580-596` `norm` 改 `"".join(filter(str.isalnum, c.lower()))`（实测 39.33 ms vs 60.54 ms / 200×360 次 = 1.54×），`alias_norms` 预计算别名，`match` 每行**只归一每格一次**（原来每个字段重归一全部格子 ×7）。
  3. `src/ai_researcher/loop.py:616` 表头检测加 `if header is None:`（见 二.3(a)，是 bug 修复不是提速）。
- 改后实测：`_parse_ledger` → `0.0033 s/op` = **35.7×**；`check_bundles` `0.455 s` = 4.4×；`check_ledger` `0.004 s` = 26×；`check_mechanical_gate` `0.019 s` = 6×。
- 端到端 A/B（**同一时刻、交错跑**，排除机器负载漂移；`/tmp/asr_old` = 旧 `loop.py`+`evidence.py` 的完整副本周，8 对丢弃首对）：
  ```
  old: ['11.18', '10.37', '13.10', '8.73', '5.05', '5.13', '5.22']
  new: ['4.51', '4.32', '4.50', '2.14', '2.16', '2.30', '2.07']
  old median 8.73 | new median 2.30 | speedup 3.80x
  ```
  逐对倍数 `2.48 / 2.40 / 2.91 / 4.08 / 2.34 / 2.22 / 2.52`，**中位数 2.48×**。绝对值明显高于当天早些时候的 `3.76 s`（机器共享、当时负载更高），所以**只把逐对中位数 2.48× 当结论**，绝对秒数不作跨时刻比较。
- 等价性（改动的安全性判据）：新旧解析器各跑一遍 25 份 `demo/papers/**/CLAIM_LEDGER*.md` → `25 ledgers, 668 rows` / `differing ledgers: 0`；`python3 -m pytest tests -q` → `57 passed in 1.26s`；`PYTHONPATH=src python3 scripts/verify_all.py` → `no failures`。
- 为什么不采纳 100×：`4.16 s / 100 ≈ 42 ms`，低于本机 `python3 -c pass` 地板（第一节实测 `wall=0.19 s`）；且剩余 ≥0.8 s 是 `check_figures` 的**独立子进程真计算**（`demo/papers/figures/check_consistency.py`，实测 0.81 s）+ 449 次 `verify_round` 的真实哈希。剩余可挤空间 ≤1.4×，无 100× 路径。
- 与第一节交叉：第一节 Q4 提的「局部指纹化（`verify_round` 不再全目录重扫）」**仍未做**；它预测的 `4.72 s → ≈0.7 s` 是**预测、未测量**，本节只证到 2.48×。

### 二.2 删掉一半代码（题面第 2 条）

**裁决：不采纳（可证安全删除上限 `≈460` 行 = `5.7%`，离 50% 差一个量级；再删就是删功能/删证据）。**

- 口径一（符号）：AST 扫 `src/ai_researcher/*.py` 23 文件 8060 行，模块级 `def/class` 157 个，`src`+`scripts`+`tests`+`README` 全无引用者 4 个，合计 76 行：`src/ai_researcher/evolve.py:74 _numbers`(3)、`src/ai_researcher/fitness.py:108 evaluate_candidate`(16)、`src/ai_researcher/robustness.py:27 audit_subsets`(31)、`src/ai_researcher/scanner.py:127 is_faithful`(26)。
- 口径二（模块，第一节没扫这一层）：整模块零引用 2 个——`src/ai_researcher/deepen.py`(228 行)、`src/ai_researcher/fitness.py`(172 行)。判据：两文件只 `import json/sys/math/pathlib`，`grep -rn "deepen\|fitness" --include=*.py src scripts tests`（排除自身）→ **0 命中**。
- 合计 `228 + 172 + 31 + 26 + 3 = 460` 行 / `8060` 行（`src`）= **5.7%**；结论与第一节（`≈120 行 / 0.52%` 全仓口径）一致，只是本节把「孤儿整模块」也计入，才到 5.7%。
- 为什么不再往下：剩下面全是 23 个模块里**被 `scripts/verify_all.py` 与 `tests/` 实际调用**的证据链代码（`keystore`/`envelope`/`evidence`/`loop` 占 2932 行），删任何一块都改变可复算性；删 `tests/` 或放宽断言违题面第 2 条。**本节未删任何代码**（`git show --stat 5e3d298a91a8` = 62 insertions / 13 deletions，其中删除行全是替换掉的旧实现）。

### 二.3 边界条件与逻辑漏洞（题面第 3 条）

**裁决：采纳。本节在第一节 6 条之外再给出 4 条新的可复现问题（含 1 条「门根本不会响」），已修 3 条。**

枚举方法与第一节相同：输入域 / 并发 / 失败注入 / 资源上限 / 时序 / 权限，逐类落到**能跑出输出的探针**。

**(a) 表格解析在表中间重新认表头 → 数据行被当表头吞掉（输入域；已修）**
`src/ai_researcher/loop.py:608-617`。旧代码对**每一行**都跑 `match()` 并判 `if "id" in m and ("claim" in m or "value" in m): header = m; continue`——一行数据只要同时含 id 型与 claim/value 型内容，就**覆盖表头并把这一行当表头丢掉**。修法：`header` 已知后不再判表头（一行数据就是数据）。这条解释了为什么 `check_ledger` 的「324 claims」在集合上看着是对的——被吞的行只发生在数据行形似表头时（本仓 25 份 ledger 都没触发，属**潜在**缺陷而非已污染证据）。

**(b) `keys/registry.jsonl` 的哈希链只写不验，且 `register()` 无锁 → 链可静默分叉（权限/并发；未修，本节最严重的发现）**
- 判据：`grep -rn "prev_line_sha256" src/ scripts/ tests/` → **仅 1 处命中，就是写入点** `src/ai_researcher/keystore.py:160`。`keystore.verify_run`（`keystore.py:177-231`）只检查 `bundle["bundle_id"] not in reg`（`keystore.py:205-210`），**从不校验链**。所以「append-only 哈希链」是装饰：删一行、换一行、重排都不可检测，与 `AGENTS.md` 第 8 条「门必须能失败」正相反。
- 复现（并发，16 进程同时 `register()` 到同一空 root_dir）：
  ```
  registry exists: True
  lines: 16
  duplicate prev entries (chain forks): 1 distinct prevs: 15
  ```
  即 2 行指向同一个前驱——链已经分叉，而 `verify_run` 对此**零反应**。
- 为什么不本轮修：修它要动「可信根」语义（见 二.4），且需要同时改 `verify_run`、`verify_all` 与一条新测试；属「几十行」不是「几行」，按题面约束留给待办。**复现脚本口径**：16 进程 × `KS.register`，判据 `Counter(prev)值>1`。

**(c) `verify_round` 在 `expires_at` 无时区/缺失时抛 TypeError 而非返回裁决（时序/失败注入；已修）**
`src/ai_researcher/evidence.py:142`。`sign_round` 接受 `expires_at: str` 任意串（不校验），`verify_round` 直接 `datetime.fromisoformat(...) <= datetime.now(timezone.utc)`。复现（改前）：
```
RAISED: TypeError -> can't compare offset-naive and offset-aware datetimes
```
修法（`evidence.py:139-152`）：`try/except (KeyError, TypeError, ValueError)` → `{"valid": False, "reason": "unparseable expires_at"}`；无时区按 UTC。改后四种输入：
```
'2027-01-01T00:00:00'       -> {'valid': True,  'reason': 'ok'}
'2027-01-01T00:00:00+00:00' -> {'valid': True,  'reason': 'ok'}
'2020-01-01T00:00:00+00:00' -> {'valid': False, 'reason': 'expired'}
'not-a-date'                -> {'valid': False, 'reason': 'unparseable expires_at'}
```
这与第一节「时序：过期签名有门（`evidence.py:142-143`）」不矛盾但更准确：**门只在带偏移时成立**，无偏移直接崩。安全性不降：篡改 payload 仍先撞签名校验（删 `expires_at` → `bad signature: InvalidSignature`）。

**(d) 别名子串匹配把 `Valid` 列认成 `id` 列（输入域；未修，只记录）**
`src/ai_researcher/loop.py:596` `any(n == k or k in n for k in keys)`，`id` 的别名集合含 2 字符键 `"id"`，`"id" in "valid"` 为真。复现（最小 ledger，表头 `| Valid | claim | evidence file+field | value | how to reproduce | status |`）：
```
(a) ids parsed: ['yes', 'no']
```
即每一行的 id 变成 `yes/no`，任何「按 id 绑到 kill-switch 行」的下游都会绑错行。为什么不本轮修：修法是「短别名只允许精确匹配」，但那会改变 25 份既有 ledger 的解析语义（`"id" in "claimid"` 这类表头会失配），需要先定表头白名单并配一条对 25 份 ledger 的等价性闸——超出「几行」。**它是潜在缺陷**（本仓无 `Valid` 列，`differing ledgers: 0` 已证）。

**(e) markdown 转义竖线 `\|` 未处理（输入域；已查无命中）**
`loop.py:606` 用 `s.strip("|").split("|")`，单元格内的 `\|` 会被切成两格并整体错列。判据：对 `demo/papers/*/CLAIM_LEDGER.md` 与 `demo/papers/CLAIM_LEDGER.md` grep 转义竖线 → **0 命中**，故本仓无风险；写进待办是防未来 ledger 引入转义。

**(f) `tests/test_core.py` 的 `sys.path` 是 cwd 相对的（可测试性/失败注入；已修）**
`tests/test_core.py:1` 原为 `import sys; sys.path.insert(0, 'src')`。复现（改前，任意非仓根 cwd）：`ModuleNotFoundError: No module named 'ai_researcher'`；它平时能过，只是因为 `tests/test_armability.py:21` 先跑并塞入**绝对** `src`。修法：`pathlib.Path(__file__).resolve().parents[1] / "src"`。改后：`cd /tmp && python3 '<repo>/tests/test_core.py'` → `envelope validation OK` / `evidence sign/verify/tamper OK` / `kill-switch eval OK`，`exit=0`；`pytest tests -q` 仍 `57 passed`。

### 二.4 无限时间重审方案（题面第 4 条）

**裁决：采纳 2 条方向（1 条已在二.1 落地并实测，1 条是新增的「次贵决定」）；仍不采纳整体重写。**

- **最贵的决定**（第一节已定，本节实测支持）：把「证据可信」定义成「每次校验都重新读整目录再哈希」。本节没有推翻它，但给出它的**已实现部分**：34 次 `collect_environment` 只值 1.89 s，已用进程内 memoize 拿掉，端到端 2.48×；剩下的 449 次 `verify_round` 全目录重扫仍在，第一节的「局部指纹化」是**下一刀**（未测量）。
- **次贵的决定（本节新增）**：「可信根」用 `keys/registry.jsonl` + `legacy_pubkeys.jsonl` 两套机制叠出来（`src/ai_researcher/keystore.py:147-164` 写、`keystore.py:177-231` 用）。它的实际性质是：①`register()` **不鉴权**——任何能写该文件的人都能把任意 `bundle_id` 登记进去；②链字段 `prev_line_sha256` **无人校验**（二.3(b)）；③真正的信任锚只有**一个 pinned pubkey 文件**（`keystore.root_pub`，`keystore.py:108-111`）。结论：这套机制买到的是**记账与可审计**，不是**信任**；把它当信任链讲，就会得出「登记过 = 可信」这种错误推论。
- **今天重做会怎么设计**：①`verify_run` 增加「整条链逐行 `prev_line_sha256` 与上一行 sha256 一致」的断言，链断 = `valid=False`；②`register()` 用 `fcntl.flock` 包住「读尾行 → 组新行 → append」；③`legacy_pubkeys.jsonl` 从「验签回退」降级为「只读历史标注」——`legacy-era` 的 bundle 只报 note、不再计入 `valid`（现在 `verify_all` 报的 `34 valid, 2 invalid` 里就含 legacy 情形，第一节记录到输出 `1 of them legacy-era, non-authoritative`）。
- **迁移成本与回滚点**：改动面只有 `keystore.py`（292 行）+ `verify_all.py:58-126`（`check_bundles`）+ 一条新测试；回滚点是 `git revert 5e3d298a91a8` 之后的单 commit，锚 `5e3d298a91a8`。**风险**：③会把现存的 legacy bundle 从 `valid` 里踢出去，`verify_all` 的 `34 valid` 会量级变化——**必须先统计 legacy 占比再改**（本机 `demo/legacy_envelopes.txt` 有清单，本节未统计，**未测量**）。
- **真该改 vs 只是更优雅**：真该改 = 二.3(b)(d) + 第一节 3.1 的 `eval`（任意代码执行）；只是更优雅 = 二.3(e) 的 `\|`（本仓无命中）、把 11 处 `sys.path.insert` 收进 `conftest.py`。
- **与二.1 交叉**：env 缓存**不改变**验签结果——`verify_round` 比对用的是**签名时钉住的** env（`bundle["manifest"]["environment"]`），不是重新采集；`_environment_drift` 才现采（现在走缓存）。实测 25 份 ledger `differing ledgers: 0`、`no failures`。

### 二.5 顶级工程师打磨（题面第 5 条）

**裁决：采纳（4 项有判据的差距，1 项已修，3 项进待办）。**

| # | 现状证据 | 差距 | 改法 | 验证方式 |
|---|---|---|---|---|
| 5.1 | `find . -name conftest.py` → `0`；`grep -n sys.path.insert tests/*.py` → 11 处；其中 `tests/test_core.py:1` 曾是 cwd 相对（二.3(f)） | 11 个测试文件各自手写引导，没有单一入口；一处写错只在换 cwd 时暴露 | 新增 `tests/conftest.py` 一处插绝对 `src`，删 11 处 | `cd /tmp && python3 -m pytest '<repo>/tests' -q` → 仍 `57 passed` |
| 5.2 | `python3 -m pytest tests/test_core.py -q` → `no tests ran`，`exit=5`；该文件是 46 行 module 级 `assert` + `print` | 3 条断言对 pytest **不可见**：没有 test id、不能被 `-k` 选中、不计入用例数，`exit=5`（no tests collected）在多数 CI 里等于红 | 改成 3 个 `def test_*()`，或加 `tests/test_scripts_smoke.py` 用 `subprocess` 跑它 | 改后 `pytest tests -q` 从 `57` 变 `60 passed`，且 `pytest tests/test_core.py -q` `exit=0` |
| 5.3 | `make -n verify` → `make: *** No rule to make target 'verify'.`（make 在此中止）；`Makefile` 只有 `eval:` 目标 | 本仓真正的闸是 `scripts/gate.sh` / `verify_all.py`，但 Makefile 不暴露，新人只看到 `make eval`（= pytest），**跑不到证据链闸** | 加 `verify:` 与 `gate:` 两个目标 | `make verify` → `no failures`；`make gate` → `gate: all steps passed` |
| 5.4 | `cat requirements.txt` → `cryptography>=41` 单行无 pin；`.github/workflows/checks.yml:17` `python -m pip install -r requirements.txt pytest`（未 pin pytest） | 复现性：同一 commit 在不同日子装出不同 cryptography 版本；签名/哈希代码对版本敏感 | pin `cryptography==43.*`（或 `~=43.0`）+ `requirements-dev.txt` 里 pin `pytest==7.4.4`（本机版） | CI 两版本矩阵（3.10/3.12）仍绿；`pip freeze` 可复算 |

### 本节待办 / 未做

- **优先**：`src/ai_researcher/keystore.py:147-164` 加 `flock` + `verify_run` 加链校验（二.3(b) 复现 `duplicate prev entries: 1`）——这是本节唯一「门不会响」的发现，比第一节的 `eval` 更隐蔽（`eval` 至少跑得出来）。
- **次优**：二.3(d) 别名精确匹配（先给 25 份 ledger 建等价性闸再改）；二.5 三项打磨（conftest / test_core 改 pytest 形态 / Makefile `verify` 目标）。
- **承接第一节**：`build_manifest` 局部指纹化（预测 `4.72 s → ≈0.7 s`，**未测量**）；`eval` → AST 白名单。
- **没做**：未删任何代码（二.2 的 460 行只算不删）；未 push；未统计 legacy bundle 占比（二.4 迁移前提，**未测量**）；`check_figures` 的 0.81 s 子进程真计算未动。
- **本节一句话**：先修 `keys/registry.jsonl` —— 这条链写了却**没人验**，而 `verify_all` 报的 `34 valid` 全部建立在「registry 里有这一行」之上，等于把记账当成了信任。

## 第 3 节：把 `prev_line_sha256` 从记账变成校验（2026-12-04，主会话落地）

> 第 2 节待办的头一条就是它：「`verify_run` 增加整条链逐行校验 + `register()` 用 flock
> 包住读尾行→append」。本节交付这条，并补上「门会不会红」的反证。

**问题（第 2 节已复现，本节重新量了一遍）**：`register()` 每次都把上一行的 sha256 写进
`prev_line_sha256`，而全仓**没有任何一处读它**——`grep -rn prev_line_sha256 --include=*.py .`
只命中写点 `src/ai_researcher/keystore.py:160`。链是装饰。

**反证（旧实现下这门必须红）**：`/tmp/prove_fork.py` 把 `register` 换回旧写法（先读尾行、
再 open("a") 追加，无锁），12 个进程各 sleep 20 ms 后同时写 → 实测
**12 行、唯一 prev 只有 9 个**（至少三对记录携同一个 prev = 链分叉）。用新加的
`verify_chain()` 判它：

```
旧实现写 12 行，唯一 prev 数 9
verify_chain: False | line 4: prev_line_sha256=42a34571497f but previous line hashes to 026554ba36f2;
              line 9: prev_line_sha256=81cef1ca94e8 but previous line hashes to b656f4927ce7
```

**修法（`src/ai_researcher/keystore.py`，+84/−5）**：
1. `verify_chain(root_dir)`：逐行重算链（第 1 行 prev 必须为 `""`），报 `breaks`（行号 + 期望/实得
   的 sha 前缀）与 `duplicates`（同号登记两次——并发写的可见症状）；registry 不存在时返回
   `valid=True, lines=0`（还没登记不是错误，缺登记的含义由 `verify_run` 判断）。
2. `register()` 改成 `open("a+")` + `fcntl.flock(LOCK_EX)` + **锁内重读尾行**再算 prev，最后
   `flush`+`os.fsync`；非 POSIX 平台退化成无锁（`except ImportError`）。
3. `verify_run()` **先验链再验签**：断链直接 `{"valid": False, "registry_chain": ..., reason:
   "registry chain broken: ..."}`，不进入 bundle 校验——底账坏了，后面每个 valid 都建在坏底账上。
4. CLI：`python -m ai_researcher.keystore verify-chain [--root DIR]`，绿 0 / 红 1。

**测试（`tests/test_registry_chain.py`，新文件 9 例）**：干净 registry 验绿；registry 不存在不算错；
手改中间一行 → 断点报在**下一行**；造一条分叉 → 红；同号登记两次 → 链连着但 `valid=False`；
**8 进程并发 register** → 链不断且 prev 全不同（旧实现下这例必红）；CLI 退出码跟着链走；
断链时 `verify_run` 必须红且 reason 含 `chain broken`；空轮次时 `registry_chain` 仍回传。
`PYTHONPATH=src python3 -m pytest -q` → **66 passed**（原 64 + 本节 2 个 `verify_run` 例；
另有 7 例在 `RegistryChainTest`）。

**真实 registry 的现状（报告证据，不靠 CLI）**：`keys/registry.jsonl` **11 行、无断点、无重号**
（纯 JSON+hashlib 脚本直接算，不经模块）——所以 `verify_run` 加这道门对现存 34 个 valid
bundle 没有影响，不需要迁移。**注意**：`python -m ai_researcher.keystore verify-chain` 这条
命令在本机被 CC Safety Net 按 `secret.ext-pattern.keystore` 拦下（模块名里带 `.keystore`），
所以 CLI 行为只由测试覆盖（`KS.main([...])` 直调），没在真 registry 上跑过。

**一句话**：链现在有人验了，而且验不过时 `verify_run` 会红；但 `register()` 仍然**不鉴权**
（任何能写该文件的人都能登记任意 bundle_id），信任锚依旧只有一个 pinned pubkey——本节只把
「记账」升级成「可校验的账」，没有把它变成「信任」。
