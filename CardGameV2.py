# ==============================================================================
# PART 1: 匯入函式庫 (Imports)
# ==============================================================================
import copy                                 # 用於複製撲克牌物件 (Card Duplicator 魔法卡使用)
import json                                 # 用於將「歷史最佳紀錄」存成 JSON 檔案
import os                                   # 用於檢查本地紀錄檔案是否存在
import random                               # 用於洗牌、隨機抽魔法卡、賭徒暴擊判定
import tkinter as tk                        # Python 內建圖形介面庫
from tkinter import messagebox              # 彈出式訊息對話框
from collections import Counter             # 統計牌型點數數量
from dataclasses import dataclass           # 簡化資料類別定義
from decimal import Decimal, ROUND_HALF_UP, getcontext  # 精確計分與四捨五入
from enum import Enum                       # 列舉牌型與魔法卡類型
from typing import Callable, Dict, List, Optional, Set, Tuple


# Use decimal half-up rounding for displayed scores (e.g. 2.25 -> 2.3).
# Score values are accumulated as Decimal so binary floating-point drift cannot
# change whether a level target has been reached.
getcontext().rounding = ROUND_HALF_UP


# ==============================================================================
# PART 2: 遊戲平衡調參中心 (GAME_CONFIG) —— 所有數值集中於此，隨時調難度與爽度！
# ==============================================================================
GAME_CONFIG = {
    # --- 1. 關卡與手數設定 ---
    "TOTAL_LEVELS": 3,                          # 總關卡數（維持 3 關）
    "LEVEL_TARGETS": {1: 50, 2: 85, 3: 135},    # 各關過關目標分數
    "MAX_HANDS_PER_LEVEL": 12,                  # 每關最大出手次數上限（設為 12；若想無限制可改成 999）
    "PAR_HANDS_FOR_BONUS": 9,                   # 速通標準手數：若在 9 手(含)內過關，獎勵額外商店重抽！
    "PAR_CLEAR_BONUS_REROLLS": 1,               # 速通達標時獎勵的商店重抽次數

    # --- 2. 免費棄牌換牌設定 ---
    "MAX_DISCARDS_PER_LEVEL": 2,                # 每關基礎免費「棄牌換牌」次數
    "MAX_CARDS_PER_DISCARD": 5,                 # 每次棄牌最多可選幾張手牌進行重抽（1～5 張）

    # --- 3. 手牌與牌堆設定 ---
    "START_MAX_HAND": 7,                        # 初始手牌上限張數
    "ABS_MAX_HAND": 14,                         # 疊加 Draw Boost 後的絕對手牌上限

    # --- 4. 基礎牌型分數設定（越稀有、張數越多的牌型報酬越高） ---
    "BASE_SCORES": {
        "SINGLE": 1.0,                          # 單張（1張）
        "PAIR": 3.0,                            # 對子（2張同點數）
        "TWO_PAIR": 6.0,                        # 兩對（5張內含兩組對子，高於拆成兩手對子）
        "THREE_KIND": 7.5,                      # 三條（3張同點數）
        "STRAIGHT": 11.0,                       # 順子（5張連續，支援 Q-K-A-2-3 頭尾相接）
        "FLUSH": 13.0,                          # 同花（5張同花色）
        "FULLHOUSE": 17.0,                      # 葫蘆（3張 + 2張）
        "FOURKIND": 24.0,                       # 四條（4張同點數 + 1張雜牌）
        "STRAIGHTFLUSH": 36.0,                  # 同花順（順子 + 同花）
    },
    "HIGH_CARD_MIN_RANK": 11,                   # 高牌獎勵門檻點數（11=J, 12=Q, 13=K, 14=A）
    "HIGH_CARD_BONUS": 0.5,                     # 高牌獎勵：打出的牌中每包含一張高牌額外加幾分（設 0 可關閉）

    # --- 5. 各關卡特殊規則與狂熱詞綴數值 ---
    "L2_SINGLE_SCORE": 0.5,                     # 第 2 關單張基礎分數
    "L2_PAIR_SCORE": 3.0,                       # 第 2 關對子基礎分數
    "L3_SINGLE_SCORE": 0.0,                     # 第 3 關單張基礎分數（仍可疊加高牌、狂熱詞綴與魔法卡加成）
    "ENABLE_LEVEL_MODIFIERS": True,             # 是否在第 2、3 關啟用隨機「賭局狂熱詞綴」（正面加成）
    "MOD_HEART_BONUS": 1.5,                     # [紅心狂熱] 每張紅心額外加分
    "MOD_HEAVY_HITTER_MULT": 1.25,              # [重裝暴擊] 打出 5 張 J/Q/K/A 時總分倍率
    "HEAVY_HITTER_MIN_RANK": 11,                 # Heavy Hitter 大牌門檻：11=J，包含 J/Q/K/A
    "MOD_FACE_GOLD_MULT": 2.0,                  # [皇室賞金] 高牌加分倍率
    "MOD_BLACK_JACKPOT_BONUS": 4.0,             # [暗夜加碼] 全黑桃/梅花出牌額外加分

    # --- 6. 魔法卡商店與效果數值 ---
    "DRAFT_AT_GAME_START": True,                # True = 開局進入第 1 關前就先選 1 張魔法卡（3關共拿3張）
    "SHOP_CHOICE_COUNT": 3,                     # 每次商店出現幾張魔法卡供挑選（建議 3 張）
    "INITIAL_REROLLS": 1,                       # 開局自帶幾次「商店重抽 (Reroll)」機會
    "MAGIC_UPGRADE_BONUS": 4.0,                 # [Hand Score Upgrade] 永久加分幅度
    "MAGIC_CARD_MULT": 1.5,                     # [Card Multiplier] 指定點數（所有花色）每張疊加的總分倍率
    "MAGIC_DRAW_BOOST": 2,                      # [Draw Boost] 手牌上限增加張數
    "MAGIC_COMBO_BONUS": 3.0,                   # [Combo Master] 連續打出相同牌型時，每層連擊額外加分
    "MAGIC_COMBO_MAX_STACKS": 4,                # [Combo Master] 連擊最高疊加層數上限
    "COMBO_ALLOW_SINGLE": False,                # [Combo Master] 是否允許單張 (SINGLE) 觸發與累積連擊（False = 排除單張）
    "MAGIC_EXTRA_DISCARDS": 2,                  # [Discard/Redraw] 每關額外增加的免費棄牌換牌次數
    "MAGIC_RISKY_WIN_MULT": 3.0,                # [Risky Pair] 賭徒對子成功時的暴擊倍率
    "MAGIC_RISKY_WIN_CHANCE": 0.5,              # [Risky Pair] 賭徒對子成功機率（0.5 = 50%）

    # --- 7. 視覺回饋門檻 ---
    "FLASH_SCORE_THRESHOLD": 15.0,              # 單手得分達到幾分以上時，魔法卡欄閃爍金光
}

RECORD_FILE = "card_game_records.json"          # 本地排行榜存檔名稱
SUIT_SYMBOLS = {"C": "♣", "D": "♦", "H": "♥", "S": "♠"}
SUIT_COLORS = {"C": "#1e272e", "S": "#1e272e", "D": "#d63031", "H": "#d63031"}


# ==============================================================================
# PART 3: 列舉與資料結構定義 (Enums & Data Classes)
# ==============================================================================
class HandType(Enum):
    INVALID = ("INVALID", "無效牌型")
    SINGLE = ("SINGLE", "單張")
    PAIR = ("PAIR", "對子")
    TWO_PAIR = ("TWO_PAIR", "兩對")
    THREE_KIND = ("THREE_KIND", "三條")
    STRAIGHT = ("STRAIGHT", "順子")
    FLUSH = ("FLUSH", "同花")
    FULLHOUSE = ("FULLHOUSE", "葫蘆")
    FOURKIND = ("FOURKIND", "四條")
    STRAIGHTFLUSH = ("STRAIGHTFLUSH", "同花順")

    def __init__(self, code: str, zh_name: str):
        self.code = code
        self.zh_name = zh_name

    @property
    def base_score(self) -> Decimal:
        """以 Decimal 讀取基礎分數，避免浮點數誤差。"""
        return Decimal(str(GAME_CONFIG["BASE_SCORES"].get(self.code, 0.0)))


class MagicType(Enum):
    HAND_SCORE_UPGRADE = "Hand Score Upgrade"   # 永久：指定牌型基礎分大幅提升
    CARD_MULTIPLIER = "Card Multiplier"         # 永久：特定點數（所有花色）每張疊加總分倍率
    DRAW_BOOST = "Draw Boost"                   # 永久：手牌上限增加
    COMBO_MASTER = "Combo Master"               # 永久：連續打出相同牌型疊加連擊分（有上限、排除單張）
    SHORT_STRAIGHT = "Short Straight"           # 永久：只需 4 張連續點數即可組成順子
    RISKY_PAIR = "Risky Pair"                   # 永久：打出對子時暴擊或歸零
    DISCARD_REDRAW = "Discard/Redraw"           # 永久：每關額外增加免費棄牌換牌次數
    SUIT_CHANGE = "Suit Change"                 # 消耗(每關重置)：更改 1 張手牌花色
    CARD_DUPLICATOR = "Card Duplicator"         # 消耗(每關重置)：複製 1 張手牌洗入牌庫


@dataclass
class Card:
    rank: int  # 2..14 (11=J, 12=Q, 13=K, 14=A)
    suit: str  # 'C', 'D', 'H', 'S'

    @property
    def rank_str(self) -> str:
        return {11: "J", 12: "Q", 13: "K", 14: "A"}.get(self.rank, str(self.rank))

    @property
    def display_str(self) -> str:
        return f"{self.rank_str}{SUIT_SYMBOLS[self.suit]}"


@dataclass
class OwnedMagic:
    mtype: MagicType
    uses: int = -1  # -1 = 永久被動, 1 = 本關可用, 0 = 本關已消耗
    param_hand_type: Optional[HandType] = None
    param_amount: float = 0.0
    param_rank: int = 0
    param_suit: str = ""
    param_draw_amount: int = 0

    @property
    def is_consumable(self) -> bool:
        return self.mtype in (MagicType.SUIT_CHANGE, MagicType.CARD_DUPLICATOR)

    def description(self) -> str:
        if self.mtype == MagicType.HAND_SCORE_UPGRADE and self.param_hand_type:
            return f"【永久】打出 {self.param_hand_type.code}（{self.param_hand_type.zh_name}）時基礎分 +{self.param_amount:.0f}"
        if self.mtype == MagicType.CARD_MULTIPLIER:
            r_str = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(self.param_rank, str(self.param_rank))
            return f"【永久】出牌每包含 1 張 [{r_str}]（不限花色），該次總分 ×{GAME_CONFIG['MAGIC_CARD_MULT']}（可疊加）"
        if self.mtype == MagicType.DRAW_BOOST:
            return f"【永久】每關手牌上限 +{self.param_draw_amount} 張，更容易湊出五張大牌"
        if self.mtype == MagicType.COMBO_MASTER:
            excl_note = "（不含單張）" if not GAME_CONFIG["COMBO_ALLOW_SINGLE"] else ""
            return (
                f"【永久】連續打出相同牌型{excl_note}時，每層連擊額外 +{GAME_CONFIG['MAGIC_COMBO_BONUS']:.0f} 分"
                f"（最高 {GAME_CONFIG['MAGIC_COMBO_MAX_STACKS']} 層）！"
            )
        if self.mtype == MagicType.SHORT_STRAIGHT:
            return "【永久】只需選取 4 張連續點數（支援 Q-K-A-2，同花色可成同花順）即可打出順子！"
        if self.mtype == MagicType.RISKY_PAIR:
            chance_pct = int(GAME_CONFIG["MAGIC_RISKY_WIN_CHANCE"] * 100)
            return f"【永久賭局】打出對子時，{chance_pct}% 機率總分 ×{GAME_CONFIG['MAGIC_RISKY_WIN_MULT']}，否則變 0 分！"
        if self.mtype == MagicType.DISCARD_REDRAW:
            return (
                f"【永久】每關免費「棄牌換牌」次數 +{GAME_CONFIG['MAGIC_EXTRA_DISCARDS']} 次"
                f"（每次最多換 {GAME_CONFIG['MAX_CARDS_PER_DISCARD']} 張）"
            )
        if self.mtype == MagicType.SUIT_CHANGE:
            return "【消耗品 / 每關重置】選 1 張手牌，將它變成任意指定花色"
        if self.mtype == MagicType.CARD_DUPLICATOR:
            return "【消耗品 / 每關重置】選 1 張手牌，複製一張完全相同的牌洗入牌庫！"
        return ""

    def short_badge(self) -> str:
        if self.mtype == MagicType.HAND_SCORE_UPGRADE and self.param_hand_type:
            return f"+{self.param_amount:.0f} {self.param_hand_type.code}"
        if self.mtype == MagicType.CARD_MULTIPLIER:
            r_str = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(self.param_rank, str(self.param_rank))
            return f"×{GAME_CONFIG['MAGIC_CARD_MULT']} 任意[{r_str}]"
        if self.mtype == MagicType.DRAW_BOOST:
            return f"手牌上限 +{self.param_draw_amount}"
        if self.mtype == MagicType.COMBO_MASTER:
            return f"連擊 +{GAME_CONFIG['MAGIC_COMBO_BONUS']:.0f}（上限{GAME_CONFIG['MAGIC_COMBO_MAX_STACKS']}層）"
        if self.mtype == MagicType.SHORT_STRAIGHT:
            return "4張即可成順子"
        if self.mtype == MagicType.RISKY_PAIR:
            chance_pct = int(GAME_CONFIG["MAGIC_RISKY_WIN_CHANCE"] * 100)
            return f"對子 {chance_pct}% ×{GAME_CONFIG['MAGIC_RISKY_WIN_MULT']}"
        if self.mtype == MagicType.DISCARD_REDRAW:
            return f"每關棄牌 +{GAME_CONFIG['MAGIC_EXTRA_DISCARDS']} 次"
        if self.is_consumable:
            return f"可用次數: {self.uses}/1"
        return ""


# ==============================================================================
# PART 4: 遊戲核心邏輯引擎 (CardGameEngine)
# ==============================================================================
class CardGameEngine:
    def __init__(self):
        self.owned_magics: List[OwnedMagic] = []
        self.level: int = 1
        self.score: Decimal = Decimal("0")
        self.plays_used: int = 0
        self.total_plays: int = 0
        self.discards_left: int = GAME_CONFIG["MAX_DISCARDS_PER_LEVEL"]
        self.rerolls_left: int = GAME_CONFIG["INITIAL_REROLLS"]
        self.deck: List[Card] = []
        self.hand: List[Card] = []
        self.current_max_hand: int = GAME_CONFIG["START_MAX_HAND"]

        # 連擊追蹤 (Combo Master 用)
        self.last_hand_type: Optional[HandType] = None
        self.combo_streak: int = 0

        # 關卡狂熱詞綴
        self.level_modifier_id: str = "NONE"
        self.level_modifier_text: str = "標準計分"

        # 歷史最佳紀錄
        self.records = self._load_records()

    # --- 本地排行榜讀寫 ---
    def _load_records(self) -> Dict:
        default = {"best_clear_hands": None, "highest_single_play": 0.0}
        if os.path.exists(RECORD_FILE):
            try:
                with open(RECORD_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if isinstance(data.get("best_clear_hands"), int):
                        default["best_clear_hands"] = data["best_clear_hands"]
                    if isinstance(data.get("highest_single_play"), (int, float)):
                        default["highest_single_play"] = float(data["highest_single_play"])
            except Exception:
                pass
        return default

    def save_records(self):
        try:
            with open(RECORD_FILE, "w", encoding="utf-8") as f:
                json.dump(self.records, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def reset_game(self):
        self.owned_magics.clear()
        self.total_plays = 0
        self.rerolls_left = GAME_CONFIG["INITIAL_REROLLS"]
        self.start_level(1)

    def start_level(self, level: int):
        self.level = level
        self.score = Decimal("0")
        self.plays_used = 0
        self.last_hand_type = None
        self.combo_streak = 0

        # 重置所有消耗型魔法卡次數
        for m in self.owned_magics:
            if m.is_consumable:
                m.uses = 1

        # 計算本關可用棄牌次數（基礎次數 + Discard/Redraw 永久加成）
        self.recalc_discards_for_level()

        # 建立標準 52 張撲克牌並洗牌
        self.deck = [Card(r, s) for s in ("C", "D", "H", "S") for r in range(2, 15)]
        random.shuffle(self.deck)

        # 設定關卡特殊規則與隨機狂熱詞綴
        self._roll_level_modifier()

        # 計算手牌上限並抽初始手牌
        self.hand = []
        self.recalc_max_hand_and_refill()

    def recalc_discards_for_level(self):
        """計算本關總棄牌次數（含 Discard/Redraw 魔法卡加成）"""
        extra = sum(GAME_CONFIG["MAGIC_EXTRA_DISCARDS"] for m in self.owned_magics if m.mtype == MagicType.DISCARD_REDRAW)
        self.discards_left = GAME_CONFIG["MAX_DISCARDS_PER_LEVEL"] + extra

    def recalc_max_hand_and_refill(self):
        """重新計算含 Draw Boost 的手牌上限並補滿手牌（開局天賦選卡後亦會呼叫）"""
        boost = sum(m.param_draw_amount for m in self.owned_magics if m.mtype == MagicType.DRAW_BOOST)
        self.current_max_hand = min(GAME_CONFIG["ABS_MAX_HAND"], GAME_CONFIG["START_MAX_HAND"] + boost)
        self.refill_hand()

    def _roll_level_modifier(self):
        """第 2、3 關隨機抽選一個賭局正面狂熱詞綴，鼓勵玩家針對性出牌"""
        if self.level == 1 or not GAME_CONFIG["ENABLE_LEVEL_MODIFIERS"]:
            self.level_modifier_id = "NONE"
            self.level_modifier_text = "Level 1 熱身賽：所有牌型依標準基礎分計算"
            return

        modifiers = [
            ("HEART_FEVER", f"♥ 紅心狂熱：出牌中每張紅心額外 +{GAME_CONFIG['MOD_HEART_BONUS']} 分！"),
            ("HEAVY_HITTER", f"💥 重裝暴擊：打出 5 張 J / Q / K / A（全部都是大牌）時，最終總分 ×{GAME_CONFIG['MOD_HEAVY_HITTER_MULT']}！"),
            ("FACE_GOLD", f"👑 皇室賞金：J / Q / K / A 高牌加分 ×{GAME_CONFIG['MOD_FACE_GOLD_MULT']}！"),
            ("BLACK_JACKPOT", f"♠♣ 暗夜加碼：出牌全為黑桃或梅花時，額外 +{GAME_CONFIG['MOD_BLACK_JACKPOT_BONUS']} 分！"),
        ]
        mod_id, mod_desc = random.choice(modifiers)
        self.level_modifier_id = mod_id
        if self.level == 2:
            self.level_modifier_text = (
                f"⚠️ L2 單張基礎 {GAME_CONFIG['L2_SINGLE_SCORE']} 分｜對子 {GAME_CONFIG['L2_PAIR_SCORE']} 分  ✦  {mod_desc}"
            )
        else:
            self.level_modifier_text = f"🚨 L3 單張基礎 {GAME_CONFIG['L3_SINGLE_SCORE']} 分（僅靠加成得分）！  ✦  {mod_desc}"

    def refill_hand(self):
        while len(self.hand) < self.current_max_hand and self.deck:
            self.hand.append(self.deck.pop())

    def has_magic(self, mtype: MagicType) -> bool:
        return any(m.mtype == mtype for m in self.owned_magics)

    @staticmethod
    def is_straight_n(ranks: List[int], length: int) -> bool:
        """判斷 length 張牌是否為頭尾相接順子 (支援 4 張或 5 張)"""
        vals = [r - 2 for r in ranks]
        if len(set(vals)) != length:
            return False
        val_set = set(vals)
        for start in range(13):
            if {(start + k) % 13 for k in range(length)} == val_set:
                return True
        return False

    def evaluate_five(self, cards: List[Card]) -> HandType:
        ranks = [c.rank for c in cards]
        suits = [c.suit for c in cards]
        is_flush = len(set(suits)) == 1
        is_str = self.is_straight_n(ranks, 5)
        counts = sorted(Counter(ranks).values(), reverse=True)

        if is_str and is_flush:
            return HandType.STRAIGHTFLUSH
        if counts == [4, 1]:
            return HandType.FOURKIND
        if counts == [3, 2]:
            return HandType.FULLHOUSE
        if is_flush:
            return HandType.FLUSH
        if is_str:
            return HandType.STRAIGHT
        if counts == [3, 1, 1]:
            return HandType.THREE_KIND
        if counts == [2, 2, 1]:
            return HandType.TWO_PAIR
        return HandType.INVALID

    def level_override_score(self, hand_type: HandType) -> Decimal:
        base = hand_type.base_score
        if self.level == 2:
            if hand_type == HandType.SINGLE:
                return Decimal(str(GAME_CONFIG["L2_SINGLE_SCORE"]))
            if hand_type == HandType.PAIR:
                return Decimal(str(GAME_CONFIG["L2_PAIR_SCORE"]))
        elif self.level == 3:
            if hand_type == HandType.SINGLE:
                return Decimal(str(GAME_CONFIG["L3_SINGLE_SCORE"]))
        return base

    def evaluate_selection(self, cards: List[Card], simulate_rng: bool = False) -> Tuple[HandType, Decimal, Decimal, str]:
        """
        評估選取牌型的得分與算式拆解：
        simulate_rng=False 用於即時預覽；simulate_rng=True 用於實際出牌（結算賭徒機率）
        回傳：(牌型, 關卡基礎分, 最終得分, 算式說明文字)
        """
        n = len(cards)
        ht = HandType.INVALID
        if n == 1:
            ht = HandType.SINGLE
        elif n == 2 and cards[0].rank == cards[1].rank:
            ht = HandType.PAIR
        elif n == 3 and len({c.rank for c in cards}) == 1:
            ht = HandType.THREE_KIND
        elif n == 4 and self.has_magic(MagicType.SHORT_STRAIGHT) and self.is_straight_n([c.rank for c in cards], 4):
            is_flush_4 = len({c.suit for c in cards}) == 1
            ht = HandType.STRAIGHTFLUSH if is_flush_4 else HandType.STRAIGHT
        elif n == 5:
            ht = self.evaluate_five(cards)

        if ht == HandType.INVALID:
            return HandType.INVALID, Decimal("0"), Decimal("0"), ""

        base = self.level_override_score(ht)
        total = base
        steps = [f"基礎 {base:.1f}"]

        # 1. 高牌加分 (預設 J/Q/K/A)
        face_count = sum(1 for c in cards if c.rank >= GAME_CONFIG["HIGH_CARD_MIN_RANK"])
        if face_count > 0 and GAME_CONFIG["HIGH_CARD_BONUS"] > 0:
            per_face = Decimal(str(GAME_CONFIG["HIGH_CARD_BONUS"])) * (
                Decimal(str(GAME_CONFIG["MOD_FACE_GOLD_MULT"])) if self.level_modifier_id == "FACE_GOLD" else Decimal("1")
            )
            face_bonus = face_count * per_face
            total += face_bonus
            steps.append(f"大牌 +{face_bonus:.1f}")

        # 2. 關卡狂熱詞綴（加法類）
        if self.level_modifier_id == "HEART_FEVER":
            hearts = sum(1 for c in cards if c.suit == "H")
            if hearts > 0:
                hb = Decimal(hearts) * Decimal(str(GAME_CONFIG["MOD_HEART_BONUS"]))
                total += hb
                steps.append(f"紅心狂熱 +{hb:.1f}")
        elif self.level_modifier_id == "BLACK_JACKPOT":
            if all(c.suit in ("S", "C") for c in cards):
                jb = Decimal(str(GAME_CONFIG["MOD_BLACK_JACKPOT_BONUS"]))
                total += jb
                steps.append(f"暗夜加碼 +{jb:.1f}")

        # 3. 魔法卡：Hand Score Upgrade
        for m in self.owned_magics:
            if m.mtype == MagicType.HAND_SCORE_UPGRADE and m.param_hand_type == ht:
                upgrade = Decimal(str(m.param_amount))
                total += upgrade
                steps.append(f"牌型升級 +{upgrade:.1f}")

        # 4. 魔法卡：Combo Master (連續同牌型加成，排除單張且受上限限制)
        combo_eligible = (ht != HandType.SINGLE) or GAME_CONFIG["COMBO_ALLOW_SINGLE"]
        if (
            combo_eligible
            and self.has_magic(MagicType.COMBO_MASTER)
            and self.last_hand_type == ht
            and self.combo_streak > 0
        ):
            eff_stacks = min(self.combo_streak, GAME_CONFIG["MAGIC_COMBO_MAX_STACKS"])
            combo_add = Decimal(eff_stacks) * Decimal(str(GAME_CONFIG["MAGIC_COMBO_BONUS"]))
            total += combo_add
            steps.append(f"{eff_stacks}連擊 +{combo_add:.1f}")

        # 5. 魔法卡：Card Multiplier (指定點數所有花色皆可觸發，每張符合都乘一次)
        for m in self.owned_magics:
            if m.mtype == MagicType.CARD_MULTIPLIER:
                match_cnt = sum(1 for c in cards if c.rank == m.param_rank)
                r_str = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(m.param_rank, str(m.param_rank))
                for _ in range(match_cnt):
                    mult = Decimal(str(GAME_CONFIG["MAGIC_CARD_MULT"]))
                    total *= mult
                    steps.append(f"王牌[{r_str}] ×{mult}")

        # 6. 關卡狂熱詞綴（重裝暴擊）
        if (
            self.level_modifier_id == "HEAVY_HITTER"
            and n == 5
            and all(c.rank >= GAME_CONFIG["HEAVY_HITTER_MIN_RANK"] for c in cards)
        ):
            hh_mult = Decimal(str(GAME_CONFIG["MOD_HEAVY_HITTER_MULT"]))
            total *= hh_mult
            steps.append(f"重裝（5 張大牌）×{hh_mult}")

        # 7. 魔法卡：Risky Pair (賭徒對子)
        if ht == HandType.PAIR and self.has_magic(MagicType.RISKY_PAIR):
            win_mult = Decimal(str(GAME_CONFIG["MAGIC_RISKY_WIN_MULT"]))
            win_chance = Decimal(str(GAME_CONFIG["MAGIC_RISKY_WIN_CHANCE"]))
            chance_pct = int(win_chance * 100)
            if not simulate_rng:
                expected = total * win_mult * win_chance
                steps.append(
                    f"🎲 賭徒對子期望值：{chance_pct}% ×{win_mult}；{100 - chance_pct}% ×0"
                )
                total = expected
            else:
                if random.random() < float(win_chance):
                    total *= win_mult
                    steps.append(f"🎰 賭徒大獎 ×{win_mult}！")
                else:
                    total = Decimal("0")
                    steps.append("💀 賭徒爆牌 ×0！")

        formula_str = " ➔ ".join(steps)
        return ht, base, total, formula_str

    def play_cards(self, indices: List[int]) -> Tuple[bool, str, Decimal]:
        if (
            not indices
            or len(set(indices)) != len(indices)
            or any(not isinstance(i, int) or i < 0 or i >= len(self.hand) for i in indices)
        ):
            return False, "出牌索引無效，請重新選取手牌。", Decimal("0")

        selected_cards = [self.hand[i] for i in indices]
        ht, base, final, formula = self.evaluate_selection(selected_cards, simulate_rng=True)
        if ht == HandType.INVALID:
            return False, "無效的出牌組合！", Decimal("0")

        # 更新連擊狀態（若單張被排除，打出單張會中斷連擊）
        combo_eligible = (ht != HandType.SINGLE) or GAME_CONFIG["COMBO_ALLOW_SINGLE"]
        if not combo_eligible:
            self.last_hand_type = None
            self.combo_streak = 0
        elif self.last_hand_type == ht:
            self.combo_streak = min(self.combo_streak + 1, GAME_CONFIG["MAGIC_COMBO_MAX_STACKS"])
        else:
            self.last_hand_type = ht
            self.combo_streak = 1

        # 移除打出的手牌並補牌
        for i in sorted(indices, reverse=True):
            self.hand.pop(i)

        self.plays_used += 1
        self.total_plays += 1
        self.score += final
        self.refill_hand()

        # 刷新單手最高分紀錄
        if final > Decimal(str(self.records["highest_single_play"])):
            self.records["highest_single_play"] = float(final)
            self.save_records()

        msg = f"打出【{ht.zh_name}】({formula}) ➔ 獲得 +{final:.1f} 分！"
        return True, msg, final

    def discard_cards(self, indices: List[int]) -> Tuple[bool, str]:
        """免費棄牌換牌：先抽新牌確保不重抽到剛丟掉的牌，再將棄牌洗回牌庫"""
        max_disc = GAME_CONFIG["MAX_CARDS_PER_DISCARD"]
        if self.discards_left <= 0:
            return False, "本關免費棄牌次數已用完！"
        if not indices or len(indices) > max_disc:
            return False, f"每次棄牌請選取 1～{max_disc} 張手牌！"
        if (
            len(set(indices)) != len(indices)
            or any(not isinstance(i, int) or i < 0 or i >= len(self.hand) for i in indices)
        ):
            return False, "棄牌索引無效，請重新選取手牌！"

        returned_cards = [self.hand.pop(i) for i in sorted(indices, reverse=True)]
        drawn = 0
        while drawn < len(returned_cards) and self.deck and len(self.hand) < self.current_max_hand:
            self.hand.append(self.deck.pop())
            drawn += 1

        self.deck.extend(returned_cards)
        random.shuffle(self.deck)

        # 若抽牌前牌庫張數不足，洗回後補齊剩餘應抽張數
        while drawn < len(returned_cards) and self.deck and len(self.hand) < self.current_max_hand:
            self.hand.append(self.deck.pop())
            drawn += 1

        self.discards_left -= 1
        return True, f"🔄 已換掉 {len(returned_cards)} 張牌，補回 {drawn} 張手牌！（牌庫不足時可能抽回原牌；本關剩餘棄牌 {self.discards_left} 次）"

    def can_reroll_shop(self) -> bool:
        """判斷剩餘未持有牌池是否足以在重抽時產生不同變化"""
        owned_types = {m.mtype for m in self.owned_magics}
        pool = [mt for mt in MagicType if mt not in owned_types]
        if len(pool) > GAME_CONFIG["SHOP_CHOICE_COUNT"]:
            return True
        return any(mt in (MagicType.HAND_SCORE_UPGRADE, MagicType.CARD_MULTIPLIER) for mt in pool)

    def generate_magic_choices(self, exclude_types: Optional[Set[MagicType]] = None) -> List[OwnedMagic]:
        owned_types = {m.mtype for m in self.owned_magics}
        pool = [mt for mt in MagicType if mt not in owned_types]
        if not pool:
            return []

        count = min(GAME_CONFIG["SHOP_CHOICE_COUNT"], len(pool))
        if exclude_types:
            fresh_pool = [mt for mt in pool if mt not in exclude_types]
            if len(fresh_pool) >= count:
                chosen_types = random.sample(fresh_pool, count)
            else:
                remainder = [mt for mt in pool if mt in exclude_types]
                chosen_types = fresh_pool + random.sample(remainder, count - len(fresh_pool))
        else:
            chosen_types = random.sample(pool, count)

        options = []
        for mt in chosen_types:
            if mt == MagicType.HAND_SCORE_UPGRADE:
                candidates = [
                    HandType.PAIR, HandType.TWO_PAIR, HandType.THREE_KIND,
                    HandType.STRAIGHT, HandType.FLUSH, HandType.FULLHOUSE, HandType.FOURKIND
                ]
                options.append(
                    OwnedMagic(
                        mtype=mt, uses=-1,
                        param_hand_type=random.choice(candidates),
                        param_amount=GAME_CONFIG["MAGIC_UPGRADE_BONUS"]
                    )
                )
            elif mt == MagicType.CARD_MULTIPLIER:
                # 下一關會使用完整 52 張牌庫，直接從 2..14 均勻抽取指定點數，避免受上一關殘餘牌庫影響
                options.append(OwnedMagic(mtype=mt, uses=-1, param_rank=random.randint(2, 14)))
            elif mt == MagicType.DRAW_BOOST:
                options.append(OwnedMagic(mtype=mt, uses=-1, param_draw_amount=GAME_CONFIG["MAGIC_DRAW_BOOST"]))
            elif mt in (
                MagicType.COMBO_MASTER,
                MagicType.SHORT_STRAIGHT,
                MagicType.RISKY_PAIR,
                MagicType.DISCARD_REDRAW,
            ):
                options.append(OwnedMagic(mtype=mt, uses=-1))
            else:
                options.append(OwnedMagic(mtype=mt, uses=1))
        return options


# ==============================================================================
# PART 5: 圖形使用者介面 (CardGameGUI)
# ==============================================================================
class CardGameGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Card Challenge")
        self.root.geometry("1160x760")
        self.root.minsize(1020, 700)
        self.root.configure(bg="#1b4d3e")

        self.engine = CardGameEngine()
        self.selected_indices: Set[int] = set()
        self.magic_card_widgets: List[tk.Frame] = []

        # 剩餘牌庫透視鏡視窗參考（防止多開、避免 grab_set 鎖死並支援即時同步刷新）
        self.deck_viewer_win: Optional[tk.Toplevel] = None
        self.deck_viewer_container: Optional[tk.Frame] = None
        self._deck_viewer_close_cb: Optional[Callable[[], None]] = None
        self._deck_viewer_owner: Optional[tk.Misc] = None

        self._build_ui()
        self.start_new_run()

    def close_deck_viewer(self):
        """安全關閉剩餘牌庫透視鏡並清理參考，避免其他模態視窗 grab_set() 時導致鎖死"""
        if self.deck_viewer_win is not None and self.deck_viewer_win.winfo_exists():
            self.deck_viewer_win.destroy()
        self.deck_viewer_win = None
        self.deck_viewer_container = None
        self._deck_viewer_close_cb = None
        self._deck_viewer_owner = None

    def start_new_run(self):
        self.close_deck_viewer()
        self.engine.reset_game()
        self.selected_indices.clear()
        self.refresh_ui("歡迎入座！先挑選一張初始天賦魔法卡吧！")
        if GAME_CONFIG["DRAFT_AT_GAME_START"]:
            self.root.after(120, lambda: self.open_magic_reward_modal(is_starting_draft=True))

    def _build_ui(self):
        # 1. 頂部 HUD 狀態列
        hud_frame = tk.Frame(self.root, bg="#12352b", pady=12, padx=20)
        hud_frame.pack(fill=tk.X)

        # 左側：關卡與分數進度
        left_hud = tk.Frame(hud_frame, bg="#12352b")
        left_hud.pack(side=tk.LEFT)

        self.lbl_level = tk.Label(left_hud, text="LEVEL 1 / 3", font=("Arial", 18, "bold"), fg="#f1c40f", bg="#12352b")
        self.lbl_level.pack(anchor="w")

        self.lbl_score = tk.Label(left_hud, text="分數: 0.0 / 50", font=("Arial", 15, "bold"), fg="#ffffff", bg="#12352b")
        self.lbl_score.pack(anchor="w", pady=(2, 4))

        self.progress_canvas = tk.Canvas(
            left_hud, width=320, height=16, bg="#0b221b", highlightthickness=1, highlightbackground="#2ecc71"
        )
        self.progress_canvas.pack(anchor="w")

        # 中間：關卡詞綴與歷史紀錄
        mid_hud = tk.Frame(hud_frame, bg="#12352b", padx=20)
        mid_hud.pack(side=tk.LEFT, fill=tk.Y)

        self.lbl_rule_badge = tk.Label(
            mid_hud, text="", font=("Arial", 11, "bold"), fg="#ffffff", bg="#27ae60", padx=12, pady=6
        )
        self.lbl_rule_badge.pack(anchor="w", pady=(2, 6))

        self.lbl_records = tk.Label(
            mid_hud, text="", font=("Arial", 10, "bold"), fg="#ffeaa7", bg="#12352b"
        )
        self.lbl_records.pack(anchor="w")

        # 右側：手數、棄牌次數、牌庫透視鏡按鈕、說明與重開
        right_hud = tk.Frame(hud_frame, bg="#12352b")
        right_hud.pack(side=tk.RIGHT)

        self.lbl_hands_left = tk.Label(
            right_hud, text="", font=("Arial", 12, "bold"), fg="#dfe6e9", bg="#12352b"
        )
        self.lbl_hands_left.pack(anchor="e", pady=(0, 6))

        btn_row = tk.Frame(right_hud, bg="#12352b")
        btn_row.pack(anchor="e")

        self.btn_deck_view = tk.Button(
            btn_row, text="🔍 剩餘牌庫 (45)", font=("Arial", 10, "bold"), bg="#16a085", fg="white",
            relief=tk.FLAT, padx=10, pady=4, cursor="hand2", command=self.open_deck_viewer_modal
        )
        self.btn_deck_view.pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row, text="📖 牌型與規則", font=("Arial", 10, "bold"), bg="#34495e", fg="white",
            relief=tk.FLAT, padx=10, pady=4, cursor="hand2", command=self.show_help_dialog
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row, text="🔄 重新開局", font=("Arial", 10, "bold"), bg="#c0392b", fg="white",
            relief=tk.FLAT, padx=10, pady=4, cursor="hand2", command=self.confirm_restart
        ).pack(side=tk.LEFT)

        # 2. 魔法卡槽區
        magic_outer = tk.Frame(self.root, bg="#174235", pady=10, padx=20)
        magic_outer.pack(fill=tk.X)

        tk.Label(
            magic_outer,
            text="✨ 持有魔法卡（紫色為永久被動；橘色消耗品請先選取下方對應手牌後，直接點擊魔法卡發動）：",
            font=("Arial", 10, "bold"), fg="#a3e4d7", bg="#174235"
        ).pack(anchor="w", pady=(0, 6))

        self.magic_bar = tk.Frame(magic_outer, bg="#174235")
        self.magic_bar.pack(fill=tk.X)

        # 3. 中央即時預覽與算式拆解區
        center_frame = tk.Frame(self.root, bg="#1b4d3e", pady=12)
        center_frame.pack(expand=True, fill=tk.BOTH)

        self.lbl_feedback = tk.Label(
            center_frame, text="", font=("Arial", 12, "bold"), fg="#ffeaa7", bg="#143b2f", padx=18, pady=8
        )
        self.lbl_feedback.pack(pady=(0, 12))

        preview_box = tk.Frame(
            center_frame, bg="#143b2f", padx=32, pady=18, highlightbackground="#2ecc71", highlightthickness=1
        )
        preview_box.pack()

        self.lbl_preview_type = tk.Label(
            preview_box, text="尚未選取手牌", font=("Arial", 18, "bold"), fg="#ffffff", bg="#143b2f"
        )
        self.lbl_preview_type.pack()

        self.lbl_preview_score = tk.Label(
            preview_box, text="點選下方 1～5 張牌以預覽牌型與即時算式", font=("Arial", 13), fg="#bdc3c7", bg="#143b2f"
        )
        self.lbl_preview_score.pack(pady=(6, 0))

        # 4. 底部操作按鈕與手牌區
        bottom_frame = tk.Frame(self.root, bg="#1b4d3e", pady=12)
        bottom_frame.pack(fill=tk.X, side=tk.BOTTOM)

        controls_frame = tk.Frame(bottom_frame, bg="#1b4d3e")
        controls_frame.pack(pady=(0, 12))

        self.btn_play = tk.Button(
            controls_frame, text="▶ 出牌 (Play)", font=("Arial", 13, "bold"),
            bg="#27ae60", fg="white", disabledforeground="#95a5a6", relief=tk.RAISED,
            padx=24, pady=8, cursor="hand2", command=self.on_play_clicked
        )
        self.btn_play.pack(side=tk.LEFT, padx=8)

        self.btn_discard = tk.Button(
            controls_frame, text="🔄 棄牌換牌 (2)", font=("Arial", 12, "bold"),
            bg="#e67e22", fg="white", disabledforeground="#95a5a6", relief=tk.RAISED,
            padx=18, pady=8, cursor="hand2", command=self.on_discard_clicked
        )
        self.btn_discard.pack(side=tk.LEFT, padx=8)

        tk.Button(
            controls_frame, text="✖ 取消選取", font=("Arial", 11, "bold"),
            bg="#7f8c8d", fg="white", padx=14, pady=8, cursor="hand2", command=self.clear_selection
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            controls_frame, text="⇅ 按點數排序", font=("Arial", 11),
            bg="#2980b9", fg="white", padx=12, pady=8, cursor="hand2", command=lambda: self.sort_hand(by="rank")
        ).pack(side=tk.LEFT, padx=(20, 6))

        tk.Button(
            controls_frame, text="⇅ 按花色排序", font=("Arial", 11),
            bg="#2980b9", fg="white", padx=12, pady=8, cursor="hand2", command=lambda: self.sort_hand(by="suit")
        ).pack(side=tk.LEFT, padx=6)

        self.hand_container = tk.Frame(bottom_frame, bg="#1b4d3e", height=160)
        self.hand_container.pack(fill=tk.X, padx=20)

    # ---------- UI 刷新與渲染 ----------
    def refresh_ui(self, feedback_text: Optional[str] = None):
        target = GAME_CONFIG["LEVEL_TARGETS"].get(self.engine.level, self.engine.level * 50)
        max_h = GAME_CONFIG["MAX_HANDS_PER_LEVEL"]
        par_h = GAME_CONFIG["PAR_HANDS_FOR_BONUS"]

        self.lbl_level.config(text=f"LEVEL {self.engine.level} / {GAME_CONFIG['TOTAL_LEVELS']}")
        self.lbl_score.config(text=f"分數: {self.engine.score:.1f} / {target}")

        # 顯示手數與速通提示
        par_note = f"（≤{par_h}手過關送重抽!）" if self.engine.plays_used <= par_h else ""
        self.lbl_hands_left.config(
            text=f"本關已出: {self.engine.plays_used}/{max_h} 手 {par_note}  |  總手數: {self.engine.total_plays}"
        )
        self.btn_deck_view.config(text=f"🔍 剩餘牌庫 ({len(self.engine.deck)})")

        # 顯示歷史最佳紀錄
        best_h = self.engine.records["best_clear_hands"]
        best_h_str = f"{best_h} 手" if best_h is not None else "尚無紀錄"
        best_s = Decimal(str(self.engine.records["highest_single_play"]))
        self.lbl_records.config(text=f"🏆 最少通關手數: {best_h_str}   |   🔥 歷史單手最高: {best_s:.1f} 分")

        # 更新分數進度條
        self.progress_canvas.delete("all")
        ratio = min(1.0, float(self.engine.score) / target) if target > 0 else 1.0
        fill_w = int(320 * ratio)
        bar_color = "#f1c40f" if ratio >= 1.0 else "#2ecc71"
        if fill_w > 0:
            self.progress_canvas.create_rectangle(0, 0, fill_w, 16, fill=bar_color, width=0)

        # 更新關卡規則與狂熱詞綴
        badge_bg = "#27ae60" if self.engine.level == 1 else ("#d35400" if self.engine.level == 2 else "#8e44ad")
        self.lbl_rule_badge.config(text=self.engine.level_modifier_text, bg=badge_bg)

        if feedback_text is not None:
            self.lbl_feedback.config(text=feedback_text)

        self._render_magic_bar()
        self._render_hand()
        self._update_preview()

        # 若剩餘牌庫透視鏡正開著，同步更新裡面的牌數
        if self.deck_viewer_win is not None and self.deck_viewer_win.winfo_exists():
            self._render_deck_viewer_content()

    def _render_magic_bar(self):
        for w in self.magic_bar.winfo_children():
            w.destroy()
        self.magic_card_widgets.clear()

        if not self.engine.owned_magics:
            tk.Label(
                self.magic_bar, text="（尚未持有魔法卡）",
                font=("Arial", 10, "italic"), fg="#95a5a6", bg="#174235", pady=12
            ).pack(anchor="w")
            return

        for idx, m in enumerate(self.engine.owned_magics):
            is_active = m.is_consumable and m.uses > 0
            bg_color = "#8e44ad" if not m.is_consumable else ("#d35400" if is_active else "#34495e")
            border_color = "#f1c40f" if is_active else "#7f8c8d"

            card_frame = tk.Frame(
                self.magic_bar, bg=bg_color, padx=12, pady=8,
                highlightbackground=border_color, highlightthickness=2,
                cursor="hand2" if is_active else "arrow"
            )
            card_frame.pack(side=tk.LEFT, padx=(0, 12))
            self.magic_card_widgets.append(card_frame)

            lbl_title = tk.Label(card_frame, text=m.mtype.value, font=("Arial", 10, "bold"), fg="#ffffff", bg=bg_color)
            lbl_title.pack(anchor="w")

            # Combo Master 即時顯示目前連擊牌型與層數進度
            if m.mtype == MagicType.COMBO_MASTER:
                max_stacks = GAME_CONFIG["MAGIC_COMBO_MAX_STACKS"]
                bonus_val = GAME_CONFIG["MAGIC_COMBO_BONUS"]
                if self.engine.last_hand_type is not None and self.engine.combo_streak > 0:
                    eff_stacks = min(self.engine.combo_streak, max_stacks)
                    badge_text = (
                        f"連擊 +{bonus_val:.0f}（目前: {self.engine.last_hand_type.zh_name} {eff_stacks}/{max_stacks}層）"
                    )
                else:
                    badge_text = f"連擊 +{bonus_val:.0f}（目前: 0/{max_stacks}層）"
            else:
                badge_text = m.short_badge()

            lbl_badge = tk.Label(card_frame, text=badge_text, font=("Arial", 10, "bold"), fg="#ffeaa7", bg=bg_color)
            lbl_badge.pack(anchor="w", pady=(2, 0))

            if m.is_consumable:
                action_hint = "點擊發動 ▶" if is_active else "本關已用完"
                lbl_hint = tk.Label(card_frame, text=action_hint, font=("Arial", 9), fg="#dfe6e9", bg=bg_color)
                lbl_hint.pack(anchor="w", pady=(2, 0))
                if is_active:
                    for widget in (card_frame, lbl_title, lbl_badge, lbl_hint):
                        widget.bind("<Button-1>", lambda e, i=idx: self.on_magic_clicked(i))

    def flash_magic_bar(self):
        """出牌獲得高分時，讓頂部魔法卡框閃爍金光增加爽感"""
        for frame in self.magic_card_widgets:
            frame.config(highlightbackground="#ffffff", highlightthickness=4)
        self.root.after(350, self._render_magic_bar)

    def _render_hand(self):
        for w in self.hand_container.winfo_children():
            w.destroy()

        inner = tk.Frame(self.hand_container, bg="#1b4d3e")
        inner.pack()

        n = len(self.engine.hand)
        card_width = 5 if n > 10 else 6

        for i, card in enumerate(self.engine.hand):
            selected = i in self.selected_indices
            slot = tk.Frame(inner, bg="#1b4d3e")
            slot.pack(side=tk.LEFT, padx=4 if n <= 10 else 2)

            pad_top = 0 if selected else 22
            pad_bottom = 22 if selected else 0
            card_bg = "#fff9db" if selected else "#ffffff"
            highlight_col = "#f1c40f" if selected else "#bdc3c7"

            btn = tk.Button(
                slot,
                text=f"{card.rank_str}\n{SUIT_SYMBOLS[card.suit]}",
                font=("Arial", 16 if n <= 10 else 14, "bold"),
                fg=SUIT_COLORS[card.suit],
                bg=card_bg,
                activebackground="#fff3bf",
                width=card_width,
                height=4,
                relief=tk.RAISED,
                bd=3 if selected else 1,
                highlightbackground=highlight_col,
                cursor="hand2",
                command=lambda idx=i: self.toggle_card(idx)
            )
            btn.pack(pady=(pad_top, pad_bottom))

    def _update_preview(self):
        max_disc_cards = GAME_CONFIG["MAX_CARDS_PER_DISCARD"]
        disc_left = self.engine.discards_left
        sel_count = len(self.selected_indices)

        # 同步更新棄牌換牌按鈕狀態與剩餘次數
        can_discard = disc_left > 0 and 1 <= sel_count <= max_disc_cards
        self.btn_discard.config(
            text=f"🔄 棄牌換牌 ({disc_left})",
            state=tk.NORMAL if can_discard else tk.DISABLED,
            bg="#e67e22" if can_discard else "#3d566e"
        )

        if not self.selected_indices:
            short_hint = " / 4張順子(短順)" if self.engine.has_magic(MagicType.SHORT_STRAIGHT) else ""
            self.lbl_preview_type.config(text="尚未選取手牌", fg="#ffffff")
            self.lbl_preview_score.config(
                text=(
                    f"支援：1張單張 / 2張對子 / 3張三條{short_hint} / 5張牌型"
                    f"（或選 1～{max_disc_cards} 張點「棄牌換牌」）"
                ),
                fg="#bdc3c7"
            )
            self.btn_play.config(state=tk.DISABLED, bg="#3d566e")
            return

        selected_cards = [self.engine.hand[i] for i in sorted(self.selected_indices)]
        ht, base, final, formula = self.engine.evaluate_selection(selected_cards, simulate_rng=False)
        cards_text = " ".join(c.display_str for c in selected_cards)

        if ht == HandType.INVALID:
            self.lbl_preview_type.config(text=f"已選 {sel_count} 張 [{cards_text}] ➔ 無效牌型", fg="#ff7675")
            if can_discard:
                hint = f"目前非合法出牌組合（可直接點「🔄 棄牌換牌」重抽這 {sel_count} 張牌）"
            elif sel_count > max_disc_cards:
                hint = f"出牌最多 5 張；棄牌換牌一次最多 {max_disc_cards} 張"
            else:
                hint = "請調整選取的牌張以組成合法牌型"
            self.lbl_preview_score.config(text=hint, fg="#fab1a0")
            self.btn_play.config(state=tk.DISABLED, bg="#3d566e")
        else:
            self.lbl_preview_type.config(text=f"{ht.code} — {ht.zh_name}  [{cards_text}]", fg="#55efc4")
            score_label = "期望得分" if self.engine.has_magic(MagicType.RISKY_PAIR) and ht == HandType.PAIR else "預估得分"
            self.lbl_preview_score.config(text=f"{formula}   ➔   {score_label}: +{final:.1f}", fg="#ffeaa7")
            self.btn_play.config(state=tk.NORMAL, bg="#27ae60")

    # ---------- 玩家互動事件 ----------
    def toggle_card(self, idx: int):
        if idx in self.selected_indices:
            self.selected_indices.remove(idx)
        else:
            self.selected_indices.add(idx)
        self._render_hand()
        self._update_preview()

    def clear_selection(self):
        self.selected_indices.clear()
        self._render_hand()
        self._update_preview()

    def sort_hand(self, by: str):
        self.selected_indices.clear()
        if by == "rank":
            self.engine.hand.sort(key=lambda c: (c.rank, c.suit), reverse=True)
        else:
            self.engine.hand.sort(key=lambda c: (c.suit, -c.rank))
        self._render_hand()
        self._update_preview()

    def on_discard_clicked(self):
        if not self.selected_indices:
            return
        indices = sorted(self.selected_indices)
        ok, msg = self.engine.discard_cards(indices)
        if ok:
            self.selected_indices.clear()
        self.refresh_ui(msg)

    def on_play_clicked(self):
        if not self.selected_indices:
            return
        indices = sorted(self.selected_indices)
        ok, msg, gained = self.engine.play_cards(indices)
        if not ok:
            self.refresh_ui(msg)
            return

        self.selected_indices.clear()
        target = GAME_CONFIG["LEVEL_TARGETS"].get(self.engine.level, self.engine.level * 50)
        max_hands = GAME_CONFIG["MAX_HANDS_PER_LEVEL"]

        # 狀況 A：過關！
        if self.engine.score >= target:
            bonus_reroll = 0
            if self.engine.plays_used <= GAME_CONFIG["PAR_HANDS_FOR_BONUS"]:
                bonus_reroll = GAME_CONFIG["PAR_CLEAR_BONUS_REROLLS"]
                self.engine.rerolls_left += bonus_reroll

            reroll_msg = f"（⚡ 速通達標！額外獲得 +{bonus_reroll} 次商店重抽機會！）" if bonus_reroll > 0 else ""
            self.refresh_ui(f"🎉 {msg} — 突破 Level {self.engine.level}！{reroll_msg}")
            if gained >= Decimal(str(GAME_CONFIG["FLASH_SCORE_THRESHOLD"])):
                self.flash_magic_bar()

            if self.engine.level >= GAME_CONFIG["TOTAL_LEVELS"]:
                # 更新最少通關手數紀錄
                prev_best = self.engine.records["best_clear_hands"]
                is_new_record = prev_best is None or self.engine.total_plays < prev_best
                if is_new_record:
                    self.engine.records["best_clear_hands"] = self.engine.total_plays
                    self.engine.save_records()

                rec_banner = "\n🏆 刷新歷史最少通關手數新紀錄！" if is_new_record else ""
                messagebox.showinfo(
                    "恭喜稱霸賭桌！",
                    f"你已成功突破全部 {GAME_CONFIG['TOTAL_LEVELS']} 關！\n\n"
                    f"最終關卡得分：{self.engine.score:.1f} / {target}\n"
                    f"本局總出牌手數：{self.engine.total_plays} 手{rec_banner}"
                )
                self.start_new_run()
            else:
                self.open_magic_reward_modal(is_starting_draft=False)
            return

        # 狀況 B：超過手數上限或無牌可出 -> 失敗
        if self.engine.plays_used >= max_hands or not self.engine.hand:
            reason = "已達本關最大出手次數上限" if self.engine.plays_used >= max_hands else "手牌與牌庫已全數耗盡"
            self.refresh_ui(f"💀 {reason}，挑戰失敗！")
            messagebox.showwarning(
                "挑戰失敗",
                f"{reason}！\nLevel {self.engine.level} 最終得分：{self.engine.score:.1f} / {target}\n\n點擊確定再來一局！"
            )
            self.start_new_run()
            return

        # 狀況 C：繼續出牌
        self.refresh_ui(msg)
        if gained >= Decimal(str(GAME_CONFIG["FLASH_SCORE_THRESHOLD"])):
            self.flash_magic_bar()

    def on_magic_clicked(self, magic_idx: int):
        magic = self.engine.owned_magics[magic_idx]
        if magic.uses <= 0:
            return

        # 1. Suit Change：更改 1 張手牌花色
        if magic.mtype == MagicType.SUIT_CHANGE:
            if len(self.selected_indices) != 1:
                self.refresh_ui("⚠️ 使用「Suit Change」前，請先在下方點選【剛好 1 張】手牌！")
                return
            card_idx = next(iter(self.selected_indices))
            self.open_suit_picker_modal(magic, card_idx)

        # 2. Card Duplicator：複製 1 張手牌洗入牌庫
        elif magic.mtype == MagicType.CARD_DUPLICATOR:
            if len(self.selected_indices) != 1:
                self.refresh_ui("⚠️ 使用「Card Duplicator」前，請先在下方點選【剛好 1 張】要複製的手牌！")
                return
            card_idx = next(iter(self.selected_indices))
            target_card = self.engine.hand[card_idx]
            cloned_card = copy.copy(target_card)
            self.engine.deck.append(cloned_card)
            random.shuffle(self.engine.deck)
            magic.uses = 0
            self.selected_indices.clear()
            self.refresh_ui(f"🧬 已發動 Card Duplicator：複製了一張【{cloned_card.display_str}】洗入剩餘牌庫中！")

    # ---------- 彈出式視窗 ----------
    def open_deck_viewer_modal(self, parent: Optional[tk.Toplevel] = None):
        """剩餘牌庫透視鏡：單例防多開、支援商店內開啟，並隨遊戲進度即時更新"""
        owner = parent if parent is not None else self.root
        self._deck_viewer_owner = owner

        if self.deck_viewer_win is not None and self.deck_viewer_win.winfo_exists():
            self.deck_viewer_win.transient(owner)
            self.deck_viewer_win.lift()
            if parent is not None:
                self.deck_viewer_win.grab_set()
            self._render_deck_viewer_content()
            return

        win = tk.Toplevel(owner)
        win.title("🔍 剩餘牌庫透視鏡 (Deck Viewer)")
        win.geometry("760x330")
        win.configure(bg="#12352b")
        win.transient(owner)
        if parent is not None:
            win.grab_set()

        self.deck_viewer_win = win
        self.deck_viewer_container = tk.Frame(win, bg="#12352b")
        self.deck_viewer_container.pack(fill=tk.BOTH, expand=True)

        def on_close():
            current_owner = self._deck_viewer_owner
            self.close_deck_viewer()
            if current_owner is not None and current_owner is not self.root and current_owner.winfo_exists():
                current_owner.grab_set()

        self._deck_viewer_close_cb = on_close
        win.protocol("WM_DELETE_WINDOW", on_close)
        self._render_deck_viewer_content()

    def _render_deck_viewer_content(self):
        if self.deck_viewer_container is None or not self.deck_viewer_container.winfo_exists():
            return
        for w in self.deck_viewer_container.winfo_children():
            w.destroy()

        counts = Counter((c.rank, c.suit) for c in self.engine.deck)
        tk.Label(
            self.deck_viewer_container,
            text=f"剩餘牌庫共 {len(self.engine.deck)} 張（亮白 = 還在牌庫、金色 = 已複製多張、暗灰 = 已打出或在手上）",
            font=("Arial", 11, "bold"), fg="#ffeaa7", bg="#12352b", pady=12
        ).pack()

        grid_frame = tk.Frame(self.deck_viewer_container, bg="#12352b", padx=15)
        grid_frame.pack()

        rank_labels = {11: "J", 12: "Q", 13: "K", 14: "A"}
        for r_idx, suit in enumerate(("S", "H", "D", "C")):
            for c_idx, rank in enumerate(range(2, 15)):
                cnt = counts.get((rank, suit), 0)
                r_str = rank_labels.get(rank, str(rank))
                disp = f"{r_str}{SUIT_SYMBOLS[suit]}" + (f"\n×{cnt}" if cnt > 1 else "")

                if cnt >= 2:
                    bg_c, fg_c = "#f1c40f", "#1e272e"
                elif cnt == 1:
                    bg_c, fg_c = "#ffffff", SUIT_COLORS[suit]
                else:
                    bg_c, fg_c = "#1e3d33", "#576574"

                lbl = tk.Label(
                    grid_frame, text=disp, font=("Arial", 10, "bold"),
                    width=5, height=2, bg=bg_c, fg=fg_c, relief=tk.GROOVE
                )
                lbl.grid(row=r_idx, column=c_idx, padx=2, pady=3)

        close_cmd = self._deck_viewer_close_cb or (
            self.deck_viewer_win.destroy if self.deck_viewer_win is not None else None
        )
        tk.Button(
            self.deck_viewer_container, text="關閉透視鏡", font=("Arial", 10, "bold"), bg="#27ae60", fg="white",
            padx=18, pady=5, cursor="hand2", command=close_cmd
        ).pack(pady=14)

    def open_suit_picker_modal(self, magic: OwnedMagic, card_idx: int):
        self.close_deck_viewer()
        card = self.engine.hand[card_idx]
        win = tk.Toplevel(self.root)
        win.title("Suit Change - 選擇新花色")
        win.geometry("380x200")
        win.configure(bg="#1e272e")
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win, text=f"將手牌 [{card.display_str}] 變更為哪種花色？",
            font=("Arial", 12, "bold"), fg="white", bg="#1e272e", pady=18
        ).pack()

        btn_row = tk.Frame(win, bg="#1e272e")
        btn_row.pack(pady=10)

        def choose(new_suit: str):
            old_disp = card.display_str
            card.suit = new_suit
            magic.uses = 0
            self.selected_indices.clear()
            win.destroy()
            self.refresh_ui(f"🎨 已發動 Suit Change：將 {old_disp} 變換為 {card.display_str}！")

        for s in ("C", "D", "H", "S"):
            is_same = (s == card.suit)
            tk.Button(
                btn_row,
                text=f"{SUIT_SYMBOLS[s]}\n{'目前' if is_same else s}",
                font=("Arial", 13, "bold"),
                fg="#7f8c8d" if is_same else SUIT_COLORS[s],
                bg="#dfe6e9" if is_same else "#ffffff",
                width=5, height=2,
                state=tk.DISABLED if is_same else tk.NORMAL,
                cursor="arrow" if is_same else "hand2",
                command=lambda suit=s: choose(suit)
            ).pack(side=tk.LEFT, padx=8)

    def open_magic_reward_modal(self, is_starting_draft: bool = False):
        """三選一魔法卡商店（支援不重複重抽 Reroll 與查看剩餘牌庫）"""
        self.close_deck_viewer()
        options = self.engine.generate_magic_choices()
        next_level = 1 if is_starting_draft else self.engine.level + 1
        if not options:
            if not is_starting_draft:
                self.engine.start_level(next_level)
            self.refresh_ui(f"進入 Level {next_level}！")
            return

        win = tk.Toplevel(self.root)
        win.title("🎰 魔法卡三選一商店")
        win.geometry("800x430")
        win.minsize(760, 400)
        win.configure(bg="#12352b")
        win.transient(self.root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", lambda: None)

        header_text = (
            "🎁 開局天賦抽選！請從 3 張魔法卡中挑選 1 張作為核心構築："
            if is_starting_draft
            else f"🏆 通過 Level {self.engine.level}！請挑選 1 張新魔法卡加入牌組："
        )
        tk.Label(win, text=header_text, font=("Arial", 14, "bold"), fg="#f1c40f", bg="#12352b", pady=14).pack()

        cards_row = tk.Frame(win, bg="#12352b")
        cards_row.pack(expand=True, fill=tk.BOTH, padx=20)

        bottom_bar = tk.Frame(win, bg="#12352b")
        bottom_bar.pack(pady=14)

        current_options: List[OwnedMagic] = list(options)

        def pick(chosen: Optional[OwnedMagic]):
            if chosen is not None:
                self.engine.owned_magics.append(chosen)
                note = f"獲得魔法卡【{chosen.mtype.value}】！Level {next_level} 開始！"
            else:
                note = f"跳過選卡，Level {next_level} 開始！"
            self.close_deck_viewer()
            win.destroy()
            if not is_starting_draft:
                self.engine.start_level(next_level)
            else:
                # 開局天賦選完後，立即套用 Draw Boost 與 Discard/Redraw 等永久效果
                self.engine.recalc_discards_for_level()
                self.engine.recalc_max_hand_and_refill()
            self.refresh_ui(note)

        def render_choices(current_opts: List[OwnedMagic]):
            for w in cards_row.winfo_children():
                w.destroy()
            for opt in current_opts:
                box = tk.Frame(
                    cards_row, bg="#1e5631", padx=14, pady=14,
                    highlightbackground="#2ecc71", highlightthickness=2
                )
                box.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=8)

                tag = "消耗型" if opt.is_consumable else "永久被動"
                tk.Label(
                    box, text=f"{opt.mtype.value}\n[{tag}]",
                    font=("Arial", 12, "bold"), fg="#ffffff", bg="#1e5631", justify="left"
                ).pack(anchor="w")

                tk.Label(
                    box, text=opt.description(), font=("Arial", 10), fg="#dfe6e9", bg="#1e5631",
                    wraplength=200, justify="left"
                ).pack(anchor="w", pady=(8, 14))

                tk.Button(
                    box, text="選擇此卡", font=("Arial", 11, "bold"),
                    bg="#f1c40f", fg="#1e272e", pady=4, cursor="hand2", command=lambda o=opt: pick(o)
                ).pack(side=tk.BOTTOM, fill=tk.X)

        def do_reroll():
            if self.engine.rerolls_left <= 0 or not self.engine.can_reroll_shop():
                return
            prev_types = {opt.mtype for opt in current_options}
            new_opts = self.engine.generate_magic_choices(exclude_types=prev_types)

            def option_signature(opt: OwnedMagic):
                return (opt.mtype, opt.param_hand_type, opt.param_rank, opt.param_amount, opt.param_draw_amount)

            # 當可選種類不足時，可能必須重複魔法卡種類；若連效果參數也完全相同，
            # 主動替可變參數卡換一個有效參數，避免浪費重抽。
            if {option_signature(o) for o in new_opts} == {option_signature(o) for o in current_options}:
                for opt in new_opts:
                    if opt.mtype == MagicType.HAND_SCORE_UPGRADE:
                        candidates = [
                            HandType.PAIR, HandType.TWO_PAIR, HandType.THREE_KIND,
                            HandType.STRAIGHT, HandType.FLUSH, HandType.FULLHOUSE, HandType.FOURKIND
                        ]
                        alternatives = [ht for ht in candidates if ht != opt.param_hand_type]
                        if alternatives:
                            opt.param_hand_type = random.choice(alternatives)
                            break
                    elif opt.mtype == MagicType.CARD_MULTIPLIER:
                        alternatives = [rank for rank in range(2, 15) if rank != opt.param_rank]
                        if alternatives:
                            opt.param_rank = random.choice(alternatives)
                            break

            self.engine.rerolls_left -= 1
            current_options[:] = new_opts
            can_reroll_again = self.engine.rerolls_left > 0 and self.engine.can_reroll_shop()
            btn_reroll.config(
                text=f"🎲 免費重抽商店 (剩餘 {self.engine.rerolls_left} 次)",
                state=tk.NORMAL if can_reroll_again else tk.DISABLED
            )
            render_choices(current_options)

        initial_can_reroll = self.engine.rerolls_left > 0 and self.engine.can_reroll_shop()
        btn_reroll = tk.Button(
            bottom_bar,
            text=f"🎲 免費重抽商店 (剩餘 {self.engine.rerolls_left} 次)",
            font=("Arial", 10, "bold"), bg="#e67e22", fg="white",
            state=tk.NORMAL if initial_can_reroll else tk.DISABLED,
            padx=14, pady=6, cursor="hand2", command=do_reroll
        )
        btn_reroll.pack(side=tk.LEFT, padx=8)

        tk.Button(
            bottom_bar,
            text=f"🔍 查看剩餘牌庫 ({len(self.engine.deck)})",
            font=("Arial", 10, "bold"), bg="#16a085", fg="white",
            padx=14, pady=6, cursor="hand2",
            command=lambda: self.open_deck_viewer_modal(parent=win)
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            bottom_bar, text="跳過不選 (Skip)", font=("Arial", 10), bg="#7f8c8d", fg="white",
            padx=14, pady=6, cursor="hand2", command=lambda: pick(None)
        ).pack(side=tk.LEFT, padx=8)

        render_choices(current_options)

    def show_help_dialog(self):
        bs = GAME_CONFIG["BASE_SCORES"]
        help_text = (
            f"【賭局目標與棄牌】\n"
            f"• 在 {GAME_CONFIG['MAX_HANDS_PER_LEVEL']} 手內突破各關目標分（L1: {GAME_CONFIG['LEVEL_TARGETS'][1]} / "
            f"L2: {GAME_CONFIG['LEVEL_TARGETS'][2]} / L3: {GAME_CONFIG['LEVEL_TARGETS'][3]}）。\n"
            f"• 每關享有 {GAME_CONFIG['MAX_DISCARDS_PER_LEVEL']} 次免費「棄牌換牌」機會（每次最多換 {GAME_CONFIG['MAX_CARDS_PER_DISCARD']} 張，不消耗出牌手數）。\n"
            f"• ⚡ 若在 {GAME_CONFIG['PAR_HANDS_FOR_BONUS']} 手內過關，額外獎勵 +{GAME_CONFIG['PAR_CLEAR_BONUS_REROLLS']} 次商店重抽！\n\n"
            f"【合法牌型與基礎分數】\n"
            f"• 1 張 — SINGLE（單張）：{bs['SINGLE']} 分（L2 基礎 {GAME_CONFIG['L2_SINGLE_SCORE']}，L3 基礎 {GAME_CONFIG['L3_SINGLE_SCORE']}，仍可疊加加成）\n"
            f"• 2 張 — PAIR（對子）：{bs['PAIR']} 分\n"
            f"• 5 張 — TWO PAIR（兩對）：{bs['TWO_PAIR']} 分\n"
            f"• 3 張 — THREE OF A KIND（三條）：{bs['THREE_KIND']} 分\n"
            f"• 5 張 — STRAIGHT（順子，支援 Q-K-A-2-3 頭尾相接）：{bs['STRAIGHT']} 分\n"
            f"• 5 張 — FLUSH（同花）：{bs['FLUSH']} 分\n"
            f"• 5 張 — FULL HOUSE（葫蘆）：{bs['FULLHOUSE']} 分\n"
            f"• 5 張 — FOUR OF A KIND（四條，4張同點數+1張雜牌）：{bs['FOURKIND']} 分\n"
            f"• 5 張 — STRAIGHT FLUSH（同花順）：{bs['STRAIGHTFLUSH']} 分\n"
            f"• 👑 高牌加分：打出的牌中每包含 1 張 J/Q/K/A 額外 +{GAME_CONFIG['HIGH_CARD_BONUS']} 分！\n"
            f"• 💥 重裝暴擊：只有 5 張牌全部都是 J/Q/K/A 時，最終總分才 ×{GAME_CONFIG['MOD_HEAVY_HITTER_MULT']}！"
        )
        messagebox.showinfo("牌型與規則說明", help_text)

    def confirm_restart(self):
        if messagebox.askyesno("重新開局", "確定要放棄目前進度並重新開局嗎？"):
            self.start_new_run()


if __name__ == "__main__":
    root = tk.Tk()
    app = CardGameGUI(root)
    root.mainloop()
