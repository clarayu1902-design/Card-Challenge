"""CardGameV2 自動化功能測試（TC-01 ～ TC-08）。

使用方式：
    python test_game.py

將本檔與 CardGameV2.py 放在同一資料夾。測試直接匯入 CardGameV2，
不會啟動遊戲主視窗；TC-01、TC-07 以輕量 Tk 假物件驗證 GUI 流程，
因此可在沒有螢幕／桌面環境的終端機執行。
"""

from __future__ import annotations

import sys
import tempfile
import traceback
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

# 保證從其他工作目錄執行 `python /path/to/test_game.py` 時也能匯入遊戲模組。
MODULE_DIR = Path(__file__).resolve().parent
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

import CardGameV2 as game  # noqa: E402 直接匯入待測遊戲模組


@contextmanager
def isolated_records():
    """將排行榜 JSON 暫存到臨時目錄，避免測試污染玩家正式紀錄。"""
    with tempfile.TemporaryDirectory(prefix="cardgame_test_") as temp_dir:
        record_path = Path(temp_dir) / "card_game_records.json"
        with patch.object(game, "RECORD_FILE", str(record_path)):
            yield record_path


class FakeWindow:
    """供 GUI 單元測試使用的最小視窗假物件。"""

    def __init__(self, owner=None):
        self.owner = owner
        self.alive = True
        self.grab_count = 0
        self.transient_owners = []
        self.lift_count = 0
        self.protocols = {}
        self.destroy_count = 0

    def title(self, *_args, **_kwargs):
        pass

    def geometry(self, *_args, **_kwargs):
        pass

    def minsize(self, *_args, **_kwargs):
        pass

    def configure(self, *_args, **_kwargs):
        pass

    def transient(self, owner):
        self.transient_owners.append(owner)

    def grab_set(self):
        self.grab_count += 1

    def lift(self):
        self.lift_count += 1

    def protocol(self, name, callback):
        self.protocols[name] = callback

    def winfo_exists(self):
        return self.alive

    def destroy(self):
        self.destroy_count += 1
        self.alive = False


class FakeFrame:
    def __init__(self, *_args, **_kwargs):
        self.pack_calls = 0

    def pack(self, *_args, **_kwargs):
        self.pack_calls += 1


class FakeRoot(FakeWindow):
    def __init__(self):
        super().__init__()
        self.after_calls = []

    def after(self, delay_ms, callback):
        self.after_calls.append((delay_ms, callback))
        return f"after-{len(self.after_calls)}"


# ---------------------------------------------------------------------------
# TC-01：新局初始化及開局魔法卡抽選排程
# ---------------------------------------------------------------------------
def test_tc01_new_run_initialization():
    with isolated_records():
        engine = game.CardGameEngine()
        root = FakeRoot()
        gui = game.CardGameGUI.__new__(game.CardGameGUI)
        gui.root = root
        gui.engine = engine
        gui.selected_indices = {0}
        gui.deck_viewer_win = None
        gui.deck_viewer_container = None
        gui._deck_viewer_close_cb = None
        gui._deck_viewer_owner = None
        gui.refresh_ui = lambda *_args, **_kwargs: None
        draft_calls = []
        gui.open_magic_reward_modal = lambda is_starting_draft=False: draft_calls.append(
            is_starting_draft
        )

        gui.start_new_run()

        target = game.GAME_CONFIG["LEVEL_TARGETS"][engine.level]
        assert engine.level == 1, f"預期 Level 1，實際 {engine.level}"
        assert len(engine.hand) == 7, f"預期 7 張手牌，實際 {len(engine.hand)}"
        assert target == 50, f"預期目標 50，實際 {target}"
        assert engine.discards_left == 2, (
            f"預期 2 次棄牌，實際 {engine.discards_left}"
        )
        assert len(root.after_calls) == 1, "沒有排程開局魔法卡抽選"
        delay, callback = root.after_calls[0]
        assert delay == 120, f"預期 120ms 後開啟選卡，實際 {delay}ms"
        callback()
        assert draft_calls == [True], f"未呼叫開局抽選，實際呼叫紀錄 {draft_calls}"
        assert gui.selected_indices == set(), "新局未清空已選取手牌"

        return (
            f"Level={engine.level}, target={target}, hand={len(engine.hand)} 張, "
            f"discards={engine.discards_left}, draft_after={delay}ms, "
            f"draft_opened={draft_calls[0]}"
        )


# ---------------------------------------------------------------------------
# TC-02：Q-K-A-2-3 頭尾相接順子
# ---------------------------------------------------------------------------
def test_tc02_wrap_around_straight():
    with isolated_records():
        engine = game.CardGameEngine()
        engine.level = 1
        engine.level_modifier_id = "NONE"
        cards = [
            game.Card(12, "C"),  # Q
            game.Card(13, "D"),  # K
            game.Card(14, "H"),  # A
            game.Card(2, "S"),
            game.Card(3, "C"),
        ]
        hand_type, base, final, formula = engine.evaluate_selection(cards)

        assert hand_type == game.HandType.STRAIGHT, (
            f"預期 STRAIGHT，實際 {hand_type.code}"
        )
        assert base == game.Decimal("11.0"), f"預期基礎 11.0，實際 {base}"
        assert final == game.Decimal("12.5"), f"預期總分 12.5，實際 {final}"

        return f"牌型={hand_type.code}, base={base}, final={final}, 算式={formula}"


# ---------------------------------------------------------------------------
# TC-03：Level 2 的 0.5 × 1.5 Decimal 精度與 ROUND_HALF_UP
# ---------------------------------------------------------------------------
def test_tc03_decimal_precision():
    with isolated_records():
        engine = game.CardGameEngine()
        engine.level = 2
        engine.level_modifier_id = "NONE"
        engine.owned_magics.append(
            game.OwnedMagic(mtype=game.MagicType.CARD_MULTIPLIER, param_rank=7)
        )
        hand_type, base, final, _formula = engine.evaluate_selection(
            [game.Card(7, "S")], simulate_rng=False
        )
        displayed = f"{final:.1f}"

        assert hand_type == game.HandType.SINGLE, f"預期 SINGLE，實際 {hand_type.code}"
        assert base == game.Decimal("0.5"), f"預期基礎 0.5，實際 {base}"
        assert final == game.Decimal("0.75"), f"預期精確值 0.75，實際 {final}"
        assert displayed == "0.8", f"預期 half-up 顯示 0.8，實際 {displayed}"

        return (
            f"牌型={hand_type.code}, base={base}, Decimal結果={final}, "
            f"一位小數顯示={displayed}"
        )


# ---------------------------------------------------------------------------
# TC-04：中心預覽分數與實際非 RNG 出牌結算一致
# ---------------------------------------------------------------------------
def test_tc04_preview_play_parity():
    with isolated_records():
        engine = game.CardGameEngine()
        engine.level = 1
        engine.level_modifier_id = "NONE"
        straight = [
            game.Card(12, "C"),
            game.Card(13, "D"),
            game.Card(14, "H"),
            game.Card(2, "S"),
            game.Card(3, "C"),
        ]
        engine.hand = straight + [game.Card(8, "D"), game.Card(9, "H")]
        engine.deck = []
        engine.current_max_hand = 7

        preview_type, _base, preview_score, preview_formula = engine.evaluate_selection(
            straight, simulate_rng=False
        )
        ok, message, actual_score = engine.play_cards([0, 1, 2, 3, 4])

        assert ok, f"實際出牌失敗：{message}"
        assert preview_type == game.HandType.STRAIGHT, (
            f"預覽牌型錯誤：{preview_type.code}"
        )
        assert actual_score == preview_score, (
            f"預覽 {preview_score} 與實際 {actual_score} 不一致"
        )
        assert engine.score == preview_score, (
            f"引擎累積分數 {engine.score} 與預覽 {preview_score} 不一致"
        )

        return (
            f"預覽={preview_score}, 實際獲得={actual_score}, "
            f"累積分數={engine.score}, 出牌成功={ok}, 預覽算式={preview_formula}"
        )


# ---------------------------------------------------------------------------
# TC-05：先從剩餘牌庫抽牌，再將棄牌放回並洗牌
# ---------------------------------------------------------------------------
def test_tc05_discard_draw_before_shuffle():
    with isolated_records():
        engine = game.CardGameEngine()
        discarded = [game.Card(14, "S"), game.Card(13, "H")]
        engine.hand = discarded + [
            game.Card(2, "C"),
            game.Card(3, "D"),
            game.Card(4, "H"),
            game.Card(5, "S"),
            game.Card(6, "C"),
        ]
        # pop() 會先抽最後一張 9D，再抽 8C。
        remaining_deck = [game.Card(8, "C"), game.Card(9, "D")]
        engine.deck = list(remaining_deck)
        engine.current_max_hand = 7
        original_hand_size = len(engine.hand)

        # 關閉洗牌隨機性，讓測試能精確觀察抽牌順序。
        with patch.object(game.random, "shuffle", side_effect=lambda _cards: None):
            ok, message = engine.discard_cards([0, 1])

        drawn_cards = engine.hand[-2:]
        expected_draw_order = list(reversed(remaining_deck))
        assert ok, f"棄牌操作失敗：{message}"
        assert drawn_cards == expected_draw_order, (
            f"預期先抽 {expected_draw_order}，實際補牌 {drawn_cards}"
        )
        assert not any(card in discarded for card in drawn_cards), (
            "抽牌時抽回剛棄掉的牌，表示沒有先抽剩餘牌庫"
        )
        assert len(engine.hand) == original_hand_size, (
            f"預期手牌仍為 {original_hand_size} 張，實際 {len(engine.hand)}"
        )
        assert len(engine.deck) == 2, f"預期棄牌洗回後牌庫 2 張，實際 {len(engine.deck)}"
        assert engine.discards_left == 1, (
            f"預期剩餘棄牌 1 次，實際 {engine.discards_left}"
        )

        return (
            f"棄牌={ [c.display_str for c in discarded] }, "
            f"先抽到={ [c.display_str for c in drawn_cards] }, "
            f"手牌={len(engine.hand)} 張, 牌庫={len(engine.deck)} 張, "
            f"剩餘棄牌={engine.discards_left}"
        )


# ---------------------------------------------------------------------------
# TC-06：Combo Master 單張重置，非單張連擊最多 4 層
# ---------------------------------------------------------------------------
def test_tc06_combo_master_single_reset():
    with isolated_records():
        engine = game.CardGameEngine()
        engine.owned_magics.append(game.OwnedMagic(mtype=game.MagicType.COMBO_MASTER))
        engine.level_modifier_id = "NONE"
        engine.deck = []
        engine.current_max_hand = 7

        # 從已達 4 層的對子連擊再打一組對子，層數仍應封頂為 4。
        engine.hand = [game.Card(5, "C"), game.Card(5, "D")]
        engine.last_hand_type = game.HandType.PAIR
        engine.combo_streak = 4
        ok_pair, pair_message, _pair_score = engine.play_cards([0, 1])
        pair_streak = engine.combo_streak

        assert ok_pair, f"對子出牌失敗：{pair_message}"
        assert pair_streak == 4, f"連擊應封頂 4 層，實際 {pair_streak} 層"

        # 接著打一張單張，應清除最後牌型與連擊層數。
        engine.hand = [game.Card(8, "S")]
        ok_single, single_message, _single_score = engine.play_cards([0])
        single_streak = engine.combo_streak

        assert ok_single, f"單張出牌失敗：{single_message}"
        assert single_streak == 0, f"單張後 combo_streak 應為 0，實際 {single_streak}"
        assert engine.last_hand_type is None, (
            f"單張後 last_hand_type 應為 None，實際 {engine.last_hand_type}"
        )

        return (
            f"連續對子後 combo_streak={pair_streak}（上限 4）, "
            f"單張後 combo_streak={single_streak}, last_hand_type={engine.last_hand_type}"
        )


# ---------------------------------------------------------------------------
# TC-07：商店內 Deck Viewer 單例、避免重複視窗並還原商店 grab
# ---------------------------------------------------------------------------
def test_tc07_deck_viewer_singleton():
    with isolated_records():
        root = FakeRoot()
        shop_window = FakeWindow(root)
        gui = game.CardGameGUI.__new__(game.CardGameGUI)
        gui.root = root
        gui.engine = game.CardGameEngine()
        gui.deck_viewer_win = None
        gui.deck_viewer_container = None
        gui._deck_viewer_close_cb = None
        gui._deck_viewer_owner = None

        created_windows = []
        render_count = []

        def fake_toplevel(owner):
            window = FakeWindow(owner)
            created_windows.append(window)
            return window

        gui._render_deck_viewer_content = lambda: render_count.append("render")

        # 不建立真實 Tk 視窗；保留 open_deck_viewer_modal 的實際程式流程。
        with patch.object(game.tk, "Toplevel", side_effect=fake_toplevel), patch.object(
            game.tk, "Frame", FakeFrame
        ):
            gui.open_deck_viewer_modal(parent=shop_window)
            first_viewer = gui.deck_viewer_win
            gui.open_deck_viewer_modal(parent=shop_window)

        assert len(created_windows) == 1, (
            f"重複開啟後應只有 1 個 Toplevel，實際 {len(created_windows)} 個"
        )
        assert gui.deck_viewer_win is first_viewer, "第二次開啟不應建立新的 Deck Viewer"
        assert first_viewer.grab_count == 2, (
            f"從商店開啟及重新聚焦應呼叫 grab_set，實際 {first_viewer.grab_count} 次"
        )
        assert first_viewer.lift_count == 1, "第二次開啟應將既有視窗置頂"
        assert len(render_count) == 2, f"預期開啟／重新聚焦各刷新一次，實際 {len(render_count)} 次"

        # 模擬使用者關閉 Deck Viewer，確認商店重新取得 grab。
        close_callback = gui._deck_viewer_close_cb
        assert callable(close_callback), "沒有建立 Deck Viewer 關閉回呼"
        close_callback()

        assert not first_viewer.winfo_exists(), "關閉回呼後 Deck Viewer 仍存在"
        assert gui.deck_viewer_win is None, "關閉後 GUI 仍保留 Deck Viewer 參照"
        assert shop_window.grab_count == 1, (
            f"關閉 Deck Viewer 後商店應重新 grab_set，實際 {shop_window.grab_count} 次"
        )

        return (
            f"建立視窗數={len(created_windows)}, Deck Viewer grab_set={first_viewer.grab_count}, "
            f"lift={first_viewer.lift_count}, render={len(render_count)}, "
            f"關閉後商店 grab_set={shop_window.grab_count}, 視窗已關閉=True"
        )


# ---------------------------------------------------------------------------
# TC-08：最高單手分數與最少通關手數 JSON 紀錄可跨重新啟動保存
# ---------------------------------------------------------------------------
def test_tc08_json_record_persistence():
    with isolated_records() as record_path:
        first_engine = game.CardGameEngine()
        first_engine.level = 3
        first_engine.level_modifier_id = "NONE"
        first_engine.score = game.Decimal("132.0")
        first_engine.total_plays = 16
        first_engine.plays_used = 0
        first_engine.hand = [game.Card(7, "C"), game.Card(7, "D")]
        first_engine.deck = []
        first_engine.current_max_hand = 7

        # 透過 GUI 的實際最終關過關處理，驗證 best_clear_hands 更新與存檔。
        gui = game.CardGameGUI.__new__(game.CardGameGUI)
        gui.engine = first_engine
        gui.selected_indices = {0, 1}
        gui.refresh_ui = lambda *_args, **_kwargs: None
        gui.flash_magic_bar = lambda: None
        gui.start_new_run = lambda: None  # 避免測試結束時真的重開 GUI／遊戲

        with patch.object(game.messagebox, "showinfo"):
            gui.on_play_clicked()

        gained = game.Decimal("3.0")
        assert first_engine.score >= game.Decimal(
            str(game.GAME_CONFIG["LEVEL_TARGETS"][3])
        ), f"測試未達成最終關目標，分數={first_engine.score}"
        assert first_engine.records["best_clear_hands"] == 17, (
            "最終關過關處理未將總出牌手數更新為 17"
        )
        assert record_path.exists(), "沒有建立 JSON 紀錄檔"

        # 建立新的 Engine，等同關閉後重新啟動程式並重新載入紀錄。
        relaunched_engine = game.CardGameEngine()
        persisted_high = relaunched_engine.records["highest_single_play"]
        persisted_best = relaunched_engine.records["best_clear_hands"]

        assert persisted_high == float(gained), (
            f"最高單手分數未保存：預期 {float(gained)}，實際 {persisted_high}"
        )
        assert persisted_best == 17, (
            f"最少通關手數未保存：預期 17，實際 {persisted_best}"
        )

        return (
            f"JSON={record_path.name}, 最終關分數={first_engine.score}, "
            f"本次單手得分={gained}, 重新載入最高單手分數={persisted_high}, "
            f"重新載入最少通關手數={persisted_best}"
        )


TESTS = [
    ("TC-01", "New run initialization", test_tc01_new_run_initialization),
    ("TC-02", "Wrap-around straight", test_tc02_wrap_around_straight),
    ("TC-03", "Decimal precision", test_tc03_decimal_precision),
    ("TC-04", "Preview vs. Play parity", test_tc04_preview_play_parity),
    ("TC-05", "Discard draw-before-shuffle", test_tc05_discard_draw_before_shuffle),
    ("TC-06", "Combo Master single reset", test_tc06_combo_master_single_reset),
    ("TC-07", "Deck Viewer singleton", test_tc07_deck_viewer_singleton),
    ("TC-08", "JSON record persistence", test_tc08_json_record_persistence),
]


def main() -> int:
    print("=" * 78)
    print("CardGameV2 功能自動化測試（TC-01 ～ TC-08）")
    print(f"待測模組：{game.__file__}")
    print("=" * 78)

    passed = 0
    failed = 0
    for test_id, title, test_func in TESTS:
        try:
            actual = test_func()
            passed += 1
            print(f"[PASS] {test_id} | {title}")
            print(f"       實際結果：{actual}")
        except Exception as exc:  # 單項失敗仍繼續執行其餘測試
            failed += 1
            print(f"[FAIL] {test_id} | {title}")
            print(f"       錯誤：{type(exc).__name__}: {exc}")
            traceback.print_exc()
        print("-" * 78)

    print(f"測試總結：{passed} PASS / {failed} FAIL / {len(TESTS)} TOTAL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
