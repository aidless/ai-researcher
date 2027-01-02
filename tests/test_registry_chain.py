"""registry 的哈希链：写入时必须原子，事后必须能验。

背景（2026-12-04 五问复现）：`register()` 每次都把上一行的 sha256 写进
`prev_line_sha256`，但全仓没有任何一处读它——16 个进程并发 register() 复现出
链分叉（两条记录携同一个 prev），`verify_run` 零反应。记账不等于可验。

四条断言，方向有意相反（只会红的检查与只会绿的检查一样没用）：
  * 干净 registry 必须验绿（否则「一切都坏」看起来像工作正常的门）；
  * 手改一行必须验红（否则链是装饰）；
  * 并发写入不得分叉（这是修复本身，旧实现下这里必红）；
  * CLI 的退出码必须跟着走（0 绿 / 1 红）。
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_researcher import keystore as KS  # noqa: E402


def _envl(bid: str) -> dict:
    return {"bundle": {"bundle_id": bid, "sha256": "0" * 64}}


def _register_one(args) -> str:
    """进程池里的入口：必须是模块级函数才能被 pickle。"""
    root, bid = args
    KS.register(_envl(bid), run_name=f"run-{bid}", root_dir=root)
    return bid


class RegistryChainTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / KS.REGISTRY).parent.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _lines(self):
        return [l for l in (self.root / KS.REGISTRY).read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_clean_registry_verifies(self):
        for i in range(3):
            KS.register(_envl(f"b{i}"), run_name="r", root_dir=self.root)
        res = KS.verify_chain(self.root)
        self.assertTrue(res["valid"], res["reason"])
        self.assertEqual(res["lines"], 3)
        self.assertEqual(res["breaks"], [])
        self.assertEqual(res["duplicates"], [])

    def test_absent_registry_is_not_an_error(self):
        res = KS.verify_chain(self.root)
        self.assertTrue(res["valid"])
        self.assertEqual(res["lines"], 0)

    def test_edited_line_breaks_the_chain(self):
        for i in range(3):
            KS.register(_envl(f"b{i}"), run_name="r", root_dir=self.root)
        f = self.root / KS.REGISTRY
        lines = f.read_text(encoding="utf-8").splitlines()
        rec = json.loads(lines[1])
        rec["sha256"] = "f" * 64          # 改内容但不改链：prev 仍指向第一行
        lines[1] = json.dumps(rec, sort_keys=True)
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        res = KS.verify_chain(self.root)
        self.assertFalse(res["valid"], "改了第二行却没被链抓到")
        self.assertEqual([b["line"] for b in res["breaks"]], [3],
                         "断点应报在第 3 行（它的 prev 指向被改过的第 2 行）")

    def test_fork_is_detected(self):
        """旧实现的样子：两行携同一个 prev。门必须红。"""
        first = json.dumps({"bundle_id": "a", "sha256": "0" * 64, "run": "r",
                            "registered_at": "t", "prev_line_sha256": ""}, sort_keys=True)
        fork = json.dumps({"bundle_id": "b", "sha256": "1" * 64, "run": "r",
                           "registered_at": "t", "prev_line_sha256": ""}, sort_keys=True)
        (self.root / KS.REGISTRY).write_text(first + "\n" + fork + "\n", encoding="utf-8")
        res = KS.verify_chain(self.root)
        self.assertFalse(res["valid"])
        self.assertEqual([b["line"] for b in res["breaks"]], [2])

    def test_duplicate_bundle_id_is_reported(self):
        (self.root / KS.REGISTRY).parent.mkdir(parents=True, exist_ok=True)
        a = json.dumps({"bundle_id": "same", "sha256": "0" * 64, "run": "r",
                        "registered_at": "t", "prev_line_sha256": ""}, sort_keys=True)
        b = json.dumps({"bundle_id": "same", "sha256": "1" * 64, "run": "r",
                        "registered_at": "t",
                        "prev_line_sha256": __import__("hashlib").sha256(a.encode()).hexdigest()},
                       sort_keys=True)
        (self.root / KS.REGISTRY).write_text(a + "\n" + b + "\n", encoding="utf-8")
        res = KS.verify_chain(self.root)
        self.assertEqual(res["breaks"], [], "链本身是连着的")
        self.assertFalse(res["valid"], "同号登记两次必须算坏")
        self.assertEqual([d["bundle_id"] for d in res["duplicates"]], ["same"])

    def test_concurrent_registers_do_not_fork(self):
        Path(self.root / KS.REGISTRY).touch()
        n = 8
        with ProcessPoolExecutor(max_workers=n) as ex:
            got = list(ex.map(_register_one, [(str(self.root), f"c{i}") for i in range(n)]))
        self.assertEqual(len(got), n)
        res = KS.verify_chain(self.root)
        self.assertTrue(res["valid"], f"并发写入分叉了：{res['reason']}")
        self.assertEqual(res["lines"], n)
        prevs = [json.loads(l)["prev_line_sha256"] for l in self._lines()]
        self.assertEqual(len(set(prevs)), n, "至少两行携了同一个 prev（链分叉）")

    def test_cli_exit_code_follows_the_chain(self):
        KS.register(_envl("x"), run_name="r", root_dir=self.root)
        self.assertEqual(KS.main(["verify-chain", "--root", str(self.root)]), 0)
        (self.root / KS.REGISTRY).write_text(
            json.dumps({"bundle_id": "x", "sha256": "0" * 64, "run": "r",
                        "registered_at": "t", "prev_line_sha256": "bogus"}, sort_keys=True) + "\n",
            encoding="utf-8")
        self.assertEqual(KS.main(["verify-chain", "--root", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()


class VerifyRunUsesTheChainTest(unittest.TestCase):
    """断链之后，`verify_run` 不能再给出「valid=True」的结论。"""

    def test_broken_chain_makes_verify_run_red(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            KS.register({"bundle": {"bundle_id": "a", "sha256": "0" * 64}},
                        run_name="r", root_dir=root)
            run_dir = root / "run-01"
            (run_dir / "round-01").mkdir(parents=True)
            # 手工造一条断链：prev 写错，别的都正常
            f = root / KS.REGISTRY
            line = json.loads(f.read_text(encoding="utf-8").splitlines()[0])
            line["prev_line_sha256"] = "deadbeef"
            f.write_text(json.dumps(line, sort_keys=True) + "\n", encoding="utf-8")
            res = KS.verify_run(run_dir, root_dir=root)
            self.assertFalse(res["valid"], "registry 断链时 verify_run 仍然说 valid")
            self.assertIn("chain broken", res["reason"])
            self.assertIn("registry_chain", res)

    def test_intact_chain_reports_chain_ok(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            run_dir = root / "run-01"
            (run_dir / "round-01").mkdir(parents=True)
            res = KS.verify_run(run_dir, root_dir=root)
            self.assertTrue(res["registry_chain"]["valid"])
            self.assertFalse(res["valid"], "没有 round 本来就不该 valid")
