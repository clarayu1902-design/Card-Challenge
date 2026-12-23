# ==============================================================================
# PART 1: 匯入所需函式庫 (Imports)
# ==============================================================================
import random                               # 匯入亂數模組，用於洗牌 (shuffle) 與隨機產生魔法卡選項
import tkinter as tk                        # 匯入 Python 內建的圖形介面 (GUI) 函式庫，並簡稱為 tk
from tkinter import messagebox              # 從 tkinter 匯入彈出式訊息視窗（如通關提示、確認重開視窗）
from collections import Counter             # 匯入計數器工具，用來快速統計 5 張牌中各點數出現的次數
from dataclasses import dataclass           # 匯入資料類別裝飾器，用來簡化「撲克牌」與「魔法卡」的結構定義
from enum import Enum                       # 匯入列舉類別，用來定義固定的牌型種類與魔法卡種類
from typing import List, Optional, Tuple    # 匯入型別提示工具（串列、可為空值、元組），讓程式碼更易讀除錯


# ==============================================================================
# PART 2: 遊戲全域常數設定 (Constants)
# ==============================================================================
DECK_CAPACITY = 52                          # 定義一副撲克牌的總張數為 52 張
START_MAX_HAND = 7                          # 定義每關初始手牌上限為 7 張
ABS_MAX_HAND = 14                           # 定義手牌數量的絕對上限為 14 張（即使疊加抽牌加成也不超過此數）
LEVEL_TARGETS = {1: 55, 2: 60, 3: 65}       # 用字典對應各關卡的過關目標分數：第1關55分、第2關60分、第3關65分

SUIT_SYMBOLS = {"C": "♣", "D": "♦", "H": "♥", "S": "♠"}                     # 花色代號轉成撲克牌符號
SUIT_COLORS = {"C": "#1e272e", "S": "#1e272e", "D": "#d63031", "H": "#d63031"} # 梅花/黑桃為深黑色，方塊/紅心為紅色
SUIT_NAMES = {"C": "梅花 ♣", "D": "方塊 ♦", "H": "紅心 ♥", "S": "黑桃 ♠"}      # 花色完整中文名稱


# ==============================================================================
# PART 3: 列舉與資料結構定義 (Enums & Data Classes)
# ==============================================================================
class HandType(Enum):
    """定義所有合法與無效的出牌牌型，每個項目包含：(英文代碼, 中文名稱, 基礎分數)"""
    INVALID = ("INVALID", "無效牌型", 0)            # 不符合規則的牌型，基礎分 0
    SINGLE = ("SINGLE", "單張", 1)                  # 1 張牌：基礎分 1
    PAIR = ("PAIR", "對子", 3)                      # 2 張同點數牌：基礎分 3
    STRAIGHT = ("STRAIGHT", "順子", 8)              # 5 張連續點數牌（支援頭尾相接）：基礎分 8
    FLUSH = ("FLUSH", "同花", 10)                   # 5 張同花色牌：基礎分 10
    FULLHOUSE = ("FULLHOUSE", "葫蘆", 12)           # 5 張牌（3張同點數 + 2張同點數）：基礎分 12
    FOURKIND = ("FOURKIND", "四條", 16)             # 5 張牌（包含 4 張同點數）：基礎分 16
    STRAIGHTFLUSH = ("STRAIGHTFLUSH", "同花順", 25) # 5 張同時滿足順子與同花：基礎分 25

    def __init__(self, code: str, zh_name: str, base_score: int):
        """初始化列舉項目時，自動將元組的三個值拆解存成屬性，方便後續直接讀取"""
        self.code = code                    # 儲存英文代碼（例如 "STRAIGHT"）
        self.zh_name = zh_name              # 儲存中文名稱（例如 "順子"）
        self.base_score = base_score        # 儲存基礎分數（例如 8）


class MagicType(Enum):
    """定義 5 種魔法卡的名稱列舉"""
    HAND_SCORE_UPGRADE = "Hand Score Upgrade"   # 永久型：指定某種非單張牌型基礎分 +3
    SUIT_CHANGE = "Suit Change"                 # 消耗型：每關可用 1 次，將 1 張手牌更改花色
    CARD_MULTIPLIER = "Card Multiplier"         # 永久型：出牌包含指定特定牌時，該次總分 ×2
    DISCARD_REDRAW = "Discard/Redraw"           # 消耗型：每關可用 1 次，將選取手牌洗回牌庫並重抽等量牌
    DRAW_BOOST = "Draw Boost"                   # 永久型：手牌上限 +2


@dataclass                                  # @dataclass 會自動幫我們產生 __init__ 初始化方法
class Card:
    """代表一張撲克牌的資料結構"""
    rank: int                               # 點數：整數 2 到 14（11=J, 12=Q, 13=K, 14=A）
    suit: str                               # 花色：字元 'C'(梅花), 'D'(方塊), 'H'(紅心), 'S'(黑桃)

    @property                               # @property 讓我們能像讀取變數一樣呼叫 card.rank_str，不需加括號
    def rank_str(self) -> str:
        """將數字點數 11~14 轉換成 J, Q, K, A 字串，2~10 則直接轉字串"""
        mapping = {11: "J", 12: "Q", 13: "K", 14: "A"}  # 建立特殊牌面點數對照表
        return mapping.get(self.rank, str(self.rank))   # 若在對照表中就回傳英文字母，否則回傳原數字字串

    @property
    def display_str(self) -> str:
        """組合點數與花色符號，例如回傳 'A♠' 或 '10♥'"""
        return f"{self.rank_str}{SUIT_SYMBOLS[self.suit]}"


@dataclass
class OwnedMagic:
    """代表玩家持有的一張魔法卡及其附加參數"""
    mtype: MagicType                                # 魔法卡類型
    uses: int = -1                                  # 剩餘使用次數：-1 代表永久被動；1 代表本關可用；0 代表本關已消耗
    param_hand_type: Optional[HandType] = None      # [Hand Score Upgrade 專用] 紀錄哪種牌型獲得加分
    param_amount: int = 0                           # [Hand Score Upgrade 專用] 紀錄加分幅度（固定為 3）
    param_rank: int = 0                             # [Card Multiplier 專用] 紀錄觸發雙倍的目標點數 (2~14)
    param_suit: str = ""                            # [Card Multiplier 專用] 紀錄觸發雙倍的目標花色 ('C','D','H','S')
    param_draw_amount: int = 0                      # [Draw Boost 專用] 紀錄手牌上限增加張數（固定為 2）

    def description(self) -> str:
        """產生魔法卡的完整中文效果說明（用於過關獎勵彈窗顯示）"""
        if self.mtype == MagicType.HAND_SCORE_UPGRADE and self.param_hand_type:
            return f"永久：打出 {self.param_hand_type.code} ({self.param_hand_type.zh_name}) 時 +{self.param_amount} 分"
        if self.mtype == MagicType.CARD_MULTIPLIER:
            r_str = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(self.param_rank, str(self.param_rank))
            return f"永久：出牌包含 [{r_str}{SUIT_SYMBOLS[self.param_suit]}] 時總分 ×2"
        if self.mtype == MagicType.DRAW_BOOST:
            return f"永久：每關手牌上限 +{self.param_draw_amount} 張"
        if self.mtype == MagicType.SUIT_CHANGE:
            return "消耗品(每關重置)：選 1 張手牌更改花色"
        if self.mtype == MagicType.DISCARD_REDRAW:
            return "消耗品(每關重置)：將選取手牌洗回牌堆並重抽等量牌"
        return ""                                   # 預設回傳空字串

    def short_badge(self) -> str:
        """產生魔法卡的簡短標籤文字（顯示在畫面上方的魔法卡槽位中）"""
        if self.mtype == MagicType.HAND_SCORE_UPGRADE and self.param_hand_type:
            return f"+{self.param_amount} {self.param_hand_type.code}"   # 例如 "+3 FLUSH"
        if self.mtype == MagicType.CARD_MULTIPLIER:
            r_str = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(self.param_rank, str(self.param_rank))
            return f"×2 [{r_str}{SUIT_SYMBOLS[self.param_suit]}]"        # 例如 "×2 [A♠]"
        if self.mtype == MagicType.DRAW_BOOST:
            return f"手牌上限 +{self.param_draw_amount}"                  # 例如 "手牌上限 +2"
        if self.mtype in (MagicType.SUIT_CHANGE, MagicType.DISCARD_REDRAW):
            return f"可用次數: {self.uses}/1"                             # 顯示本關剩餘 1/1 或 0/1 次
        return ""


# ==============================================================================
# PART 4: 遊戲核心邏輯引擎 (CardGameEngine - 純資料與規則運算，不含畫面)
# ==============================================================================
class CardGameEngine:
    def __init__(self):
        """初始化遊戲引擎的所有狀態變數"""
        self.owned_magics: List[OwnedMagic] = []    # 玩家目前持有的魔法卡清單
        self.level: int = 1                         # 目前關卡編號（1 ~ 3）
        self.score: float = 0.0                     # 目前關卡累積得分（支援小數點，如 0.5 分）
        self.plays_used: int = 0                    # 本關已使用的出牌手數
        self.total_plays: int = 0                   # 整場遊戲三關累計的總出牌手數
        self.deck: List[Card] = []                  # 剩餘牌堆串列
        self.hand: List[Card] = []                  # 玩家目前手牌串列
        self.current_max_hand: int = START_MAX_HAND # 本關手牌上限張數

    def reset_game(self):
        """重置整場遊戲（清空魔法卡與總手數，並從 Level 1 開始）"""
        self.owned_magics.clear()                   # 清空已擁有的魔法卡
        self.total_plays = 0                        # 總出牌手數歸零
        self.start_level(1)                         # 啟動第 1 關

    def start_level(self, level: int):
        """初始化指定關卡的牌堆、手牌與消耗品次數"""
        self.level = level                          # 設定目前關卡數
        self.score = 0.0                            # 本關分數歸零
        self.plays_used = 0                         # 本關出牌手數歸零

        # 每關開始時，若玩家持有消耗型魔法卡，將其可用次數重置為 1
        for m in self.owned_magics:
            if m.mtype in (MagicType.SUIT_CHANGE, MagicType.DISCARD_REDRAW):
                m.uses = 1

        # 用雙層串列生成式建立 52 張不重複撲克牌（4種花色 × 2到14點）
        self.deck = [Card(r, s) for s in ("C", "D", "H", "S") for r in range(2, 15)]
        random.shuffle(self.deck)                   # 就地隨機洗牌

        # 加總所有 Draw Boost 魔法卡提供的手牌上限加成
        boost = sum(m.param_draw_amount for m in self.owned_magics if m.mtype == MagicType.DRAW_BOOST)
        # 計算本關手牌上限，並用 min() 確保不超過絕對上限 14 張
        self.current_max_hand = min(ABS_MAX_HAND, START_MAX_HAND + boost)
        self.hand = []                              # 清空上一關的手牌
        self.refill_hand()                          # 抽滿初始手牌

    def refill_hand(self):
        """從牌堆頂端抽牌，直到手牌補滿上限或牌堆抽空為止"""
        while len(self.hand) < self.current_max_hand and self.deck:
            self.hand.append(self.deck.pop())       # pop() 從牌堆尾端彈出一張牌並加入手牌

    @staticmethod                                   # 靜態方法：不需要用到 self 狀態，純粹做數學邏輯判斷
    def is_straight_five(ranks: List[int]) -> bool:
        """判斷 5 個點數是否構成順子（支援頭尾相接 wrap-around，例如 Q-K-A-2-3）"""
        vals = [r - 2 for r in ranks]               # 將點數 2..14 映射為 0..12，方便做模數 (mod 13) 運算
        if len(set(vals)) != 5:                     # 轉成集合 (set) 若長度不為 5，代表有重複點數，必非順子
            return False
        val_set = set(vals)                         # 將玩家選的 5 張牌轉為集合
        for start in range(13):                     # 嘗試 0..12 每一種可能的順子起點
            # 產生從 start 開始連續 5 個 mod 13 的數字集合，若與玩家手牌集合完全相等即為順子
            if {(start + k) % 13 for k in range(5)} == val_set:
                return True
        return False                                # 13 種起點皆不符合則回傳 False

    def evaluate_five(self, cards: List[Card]) -> HandType:
        """評估 5 張牌的牌型等級（由最高分牌型往下依序檢查）"""
        ranks = [c.rank for c in cards]             # 取出 5 張牌的點數串列
        suits = [c.suit for c in cards]             # 取出 5 張牌的花色串列
        is_flush = len(set(suits)) == 1             # 若花色集合只有 1 種元素，代表 5 張全同花
        is_str = self.is_straight_five(ranks)       # 呼叫順子判斷函式
        # 用 Counter 統計各點數出現次數並由大到小排序（例如葫蘆會得到 [3, 2]，四條會得到 [4, 1]）
        counts = sorted(Counter(ranks).values(), reverse=True)

        if is_str and is_flush:                     # 同時是順子又是同花 -> 同花順
            return HandType.STRAIGHTFLUSH
        if counts == [4, 1]:                        # 4 張同點數 + 1 張雜牌 -> 四條
            return HandType.FOURKIND
        if counts == [3, 2]:                        # 3 張同點數 + 2 張同點數 -> 葫蘆
            return HandType.FULLHOUSE
        if is_flush:                                # 僅同花 -> 同花
            return HandType.FLUSH
        if is_str:                                  # 僅順子 -> 順子
            return HandType.STRAIGHT
        return HandType.INVALID                     # 以上皆非 -> 無效五張組合

    def level_override_score(self, hand_type: HandType) -> float:
        """根據目前關卡特殊規則，覆寫特定牌型的基礎分數"""
        base = float(hand_type.base_score)          # 先取得該牌型的標準基礎分
        if self.level == 2:                         # 第 2 關特殊規則：
            if hand_type == HandType.SINGLE:
                return 0.5                          #   單張降為 0.5 分
            #if hand_type == HandType.PAIR:
                #return 4.0                          #   對子提升為 4.0 分
        elif self.level == 3:                       # 第 3 關特殊規則：
            if hand_type == HandType.SINGLE:
                return 0.0                          #   單張變為 0.0 分
        return base                                 # 其他情況回傳原本基礎分

    def evaluate_selection(self, cards: List[Card]) -> Tuple[HandType, float, float]:
        """計算選取卡片的結果，回傳元組：(牌型, 關卡基礎分, 套用魔法卡後的最終得分)"""
        n = len(cards)                              # 取得選取的張數
        if n == 1:                                  # 選 1 張必為單張
            ht = HandType.SINGLE
        elif n == 2 and cards[0].rank == cards[1].rank: # 選 2 張且點數相同為對子
            ht = HandType.PAIR
        elif n == 5:                                # 選 5 張則交由 evaluate_five 判定
            ht = self.evaluate_five(cards)
        else:                                       # 選 0、3、4 張或點數不同的 2 張皆為無效
            ht = HandType.INVALID

        if ht == HandType.INVALID:                  # 若無效直接回傳 0 分
            return HandType.INVALID, 0.0, 0.0

        base = self.level_override_score(ht)        # 計算關卡覆寫後的基礎分
        final = base                                # 初始化最終得分等於基礎分

        # 第一階段加成：檢查所有永久加分魔法卡 (Hand Score Upgrade)
        for m in self.owned_magics:
            if m.mtype == MagicType.HAND_SCORE_UPGRADE and m.param_hand_type == ht:
                final += float(m.param_amount)      # 符合升級牌型則加上 +3 分

        # 第二階段倍率：檢查所有特定牌倍數魔法卡 (Card Multiplier)
        for m in self.owned_magics:
            if m.mtype == MagicType.CARD_MULTIPLIER:
                # 只要本次打出的牌中包含指定的花色與點數，總分就乘以 2
                if any(c.rank == m.param_rank and c.suit == m.param_suit for c in cards):
                    final *= 2.0

        return ht, base, final                      # 回傳牌型、基礎分與最終得分

    def play_cards(self, indices: List[int]) -> Tuple[bool, str]:
        """執行出牌動作：驗證合法性、從手牌移除、累加分數與手數、並補牌"""
        selected_cards = [self.hand[i] for i in indices]            # 根據索引取出對應的手牌物件
        ht, base, final = self.evaluate_selection(selected_cards)   # 評估牌型與得分
        if ht == HandType.INVALID:                                  # 若牌型無效則拒絕出牌
            return False, "無效的出牌組合！請選擇 1 張、2 張同點數對子，或 5 張合法牌型。"

        # 必須「由大到小」排序索引再 pop() 移除，否則先移除前面的元素會導致後面索引錯位
        for i in sorted(indices, reverse=True):
            self.hand.pop(i)

        self.plays_used += 1                        # 本關出牌手數 +1
        self.total_plays += 1                       # 總出牌手數 +1
        self.score += final                         # 累加本次得分到關卡總分
        self.refill_hand()                          # 補牌至手牌上限

        msg = f"打出 {ht.code}（{ht.zh_name}）！基礎分 {base:.1f} ➔ 最終得分 +{final:.1f}"
        return True, msg                            # 回傳成功狀態與提示訊息

    def generate_magic_choices(self) -> List[OwnedMagic]:
        """過關時，從玩家「尚未擁有」的魔法類型中隨機抽取最多 2 張作為獎勵選項"""
        owned_types = {m.mtype for m in self.owned_magics}          # 收集目前已擁有的魔法類型集合
        pool = [mt for mt in MagicType if mt not in owned_types]    # 篩選出尚未擁有的魔法類型
        if not pool:                                                # 若 5 種全滿則回傳空串列
            return []

        chosen_types = random.sample(pool, min(2, len(pool)))       # 從候選池中不重複隨機抽出 1~2 種
        options = []                                                # 用來存放生成的 OwnedMagic 物件
        for mt in chosen_types:
            if mt == MagicType.HAND_SCORE_UPGRADE:
                # 隨機挑選一種非 SINGLE 的牌型作為永久 +3 分對象
                candidates = [
                    HandType.PAIR, HandType.STRAIGHT, HandType.FLUSH,
                    HandType.FULLHOUSE, HandType.FOURKIND, HandType.STRAIGHTFLUSH,
                ]
                options.append(
                    OwnedMagic(mtype=mt, uses=-1, param_hand_type=random.choice(candidates), param_amount=3)
                )
            elif mt == MagicType.CARD_MULTIPLIER:
                # 隨機挑選一張撲克牌（點數 2~14、花色 C/D/H/S）作為雙倍觸發牌
                options.append(
                    OwnedMagic(mtype=mt, uses=-1, param_rank=random.randint(2, 14), param_suit=random.choice(["C", "D", "H", "S"]))
                )
            elif mt == MagicType.DRAW_BOOST:
                # 手牌上限固定 +2
                options.append(OwnedMagic(mtype=mt, uses=-1, param_draw_amount=2))
            else:
                # Suit Change 與 Discard/Redraw 為消耗型，初始可用次數設為 1
                options.append(OwnedMagic(mtype=mt, uses=1))
        return options


# ==============================================================================
# PART 5: 圖形使用者介面 (CardGameGUI) - 初始化與版面建構
# ==============================================================================
class CardGameGUI:
    def __init__(self, root: tk.Tk):
        """建立主視窗設定、初始化遊戲引擎與玩家選取狀態"""
        self.root = root                                # 儲存 Tkinter 根視窗物件
        self.root.title("Card Challenge") # 設定視窗標題列文字
        self.root.geometry("1120x740")                  # 設定視窗初始寬度 1120px、高度 740px
        self.root.minsize(980, 680)                     # 限制視窗最小縮放尺寸，避免按鈕被擠壓變形
        self.root.configure(bg="#1b4d3e")               # 設定視窗背景色為經典撲克牌桌深綠色

        self.engine = CardGameEngine()                  # 實例化遊戲核心引擎
        self.selected_indices: set[int] = set()         # 用集合 (set) 儲存玩家目前點擊選取的手牌索引
        self._debug_window = None                       # 隱藏的 Demo／開發者面板視窗

        # 隱藏快捷鍵：Ctrl + Shift + D。一般玩家畫面不會顯示任何開發者按鈕。
        self.root.bind_all("<Control-Shift-d>", self.toggle_debug_panel)
        self.root.bind_all("<Control-Shift-D>", self.toggle_debug_panel)

        self._build_ui()                                # 呼叫內部方法建立所有畫面元件
        self.engine.reset_game()                        # 啟動第 1 關遊戲資料
        self.refresh_ui("歡迎來到牌桌！點選下方手牌即可即時預覽牌型與分數。") # 首次刷新畫面

    def _build_ui(self):
        """建構上、中、下三段式牌桌版面配置"""
        # --- 1. 頂部 HUD 狀態列 (顯示關卡、分數進度條、特殊規則、手數與功能鈕) ---
        hud_frame = tk.Frame(self.root, bg="#12352b", pady=12, padx=20) # 建立深綠底色容器
        hud_frame.pack(fill=tk.X)                                       # 橫向填滿整個視窗寬度

        # 左側區塊：關卡標題、分數文字與進度條
        left_hud = tk.Frame(hud_frame, bg="#12352b")
        left_hud.pack(side=tk.LEFT)                                     # 靠左對齊

        self.lbl_level = tk.Label(
            left_hud, text="LEVEL 1 / 3", font=("Arial", 18, "bold"), fg="#f1c40f", bg="#12352b"
        )
        self.lbl_level.pack(anchor="w")                                 # anchor="w" 代表文字靠西側(左)對齊

        self.lbl_score = tk.Label(
            left_hud, text="分數: 0.0 / 55", font=("Arial", 15, "bold"), fg="#ffffff", bg="#12352b"
        )
        self.lbl_score.pack(anchor="w", pady=(2, 4))                    # 上方留白 2px、下方留白 4px

        # 用 Canvas 畫布自製一條 320x16 像素的分數進度條
        self.progress_canvas = tk.Canvas(
            left_hud, width=320, height=16, bg="#0b221b", highlightthickness=1, highlightbackground="#2ecc71"
        )
        self.progress_canvas.pack(anchor="w")

        # 中間區塊：關卡特殊規則警示標籤
        mid_hud = tk.Frame(hud_frame, bg="#12352b", padx=25)
        mid_hud.pack(side=tk.LEFT, fill=tk.Y)

        self.lbl_rule_badge = tk.Label(
            mid_hud, text="本關規則：標準計分", font=("Arial", 11, "bold"),
            fg="#ffffff", bg="#27ae60", padx=12, pady=6
        )
        self.lbl_rule_badge.pack(pady=8)

        # 右側區塊：已出牌手數、剩餘牌庫張數、說明鈕與重開鈕
        right_hud = tk.Frame(hud_frame, bg="#12352b")
        right_hud.pack(side=tk.RIGHT)                                   # 靠右對齊

        self.lbl_stats = tk.Label(
            right_hud, text="已出牌手數: 0  |  剩餘牌庫: 45", font=("Arial", 12, "bold"),
            fg="#dfe6e9", bg="#12352b"
        )
        self.lbl_stats.pack(anchor="e", pady=(0, 6))                    # anchor="e" 代表靠東側(右)對齊

        btn_row = tk.Frame(right_hud, bg="#12352b")                     # 放置右上角兩顆小按鈕的橫向容器
        btn_row.pack(anchor="e")

        tk.Button(
            btn_row, text="📖 牌型與規則說明", font=("Arial", 10, "bold"), bg="#34495e", fg="white",
            relief=tk.FLAT, padx=10, pady=4, cursor="hand2", command=self.show_help_dialog
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row, text="🔄 重新開局", font=("Arial", 10, "bold"), bg="#c0392b", fg="white",
            relief=tk.FLAT, padx=10, pady=4, cursor="hand2", command=self.confirm_restart
        ).pack(side=tk.LEFT)

        # --- 2. 魔法卡槽區 (橫向展示玩家擁有的魔法卡) ---
        magic_outer = tk.Frame(self.root, bg="#174235", pady=10, padx=20)
        magic_outer.pack(fill=tk.X)

        tk.Label(
            magic_outer,
            text="✨ 持有魔法卡（消耗型魔法卡請先選取下方手牌後，直接點擊卡片發動）：",
            font=("Arial", 10, "bold"), fg="#a3e4d7", bg="#174235"
        ).pack(anchor="w", pady=(0, 6))

        self.magic_bar = tk.Frame(magic_outer, bg="#174235")            # 動態放入魔法卡小卡片的容器
        self.magic_bar.pack(fill=tk.X)

        # --- 3. 中央預覽與系統訊息區 ---
        center_frame = tk.Frame(self.root, bg="#1b4d3e", pady=15)
        center_frame.pack(expand=True, fill=tk.BOTH)                    # expand=True 讓中央區域自動填滿剩餘垂直空間

        # 顯示操作回饋或警告的橫幅標籤
        self.lbl_feedback = tk.Label(
            center_frame, text="", font=("Arial", 12, "bold"), fg="#ffeaa7", bg="#143b2f", padx=18, pady=8
        )
        self.lbl_feedback.pack(pady=(0, 14))

        # 即時牌型與分數預覽方框
        preview_box = tk.Frame(
            center_frame, bg="#143b2f", padx=30, pady=18, highlightbackground="#2ecc71", highlightthickness=1
        )
        preview_box.pack()

        self.lbl_preview_type = tk.Label(
            preview_box, text="尚未選取手牌", font=("Arial", 18, "bold"), fg="#ffffff", bg="#143b2f"
        )
        self.lbl_preview_type.pack()

        self.lbl_preview_score = tk.Label(
            preview_box, text="點選下方 1 張、2 張（對子）或 5 張牌以預覽得分",
            font=("Arial", 13), fg="#bdc3c7", bg="#143b2f"
        )
        self.lbl_preview_score.pack(pady=(6, 0))

        # --- 4. 底部操作按鈕與手牌區 ---
        bottom_frame = tk.Frame(self.root, bg="#1b4d3e", pady=12)
        bottom_frame.pack(fill=tk.X, side=tk.BOTTOM)                    # 固定貼齊視窗最底部

        controls_frame = tk.Frame(bottom_frame, bg="#1b4d3e")           # 放置「出牌、取消、排序」按鈕的橫列
        controls_frame.pack(pady=(0, 12))

        self.btn_play = tk.Button(
            controls_frame, text="▶ 出牌 (Play)", font=("Arial", 13, "bold"),
            bg="#27ae60", fg="white", disabledforeground="#95a5a6", relief=tk.RAISED,
            padx=22, pady=8, cursor="hand2", command=self.on_play_clicked
        )
        self.btn_play.pack(side=tk.LEFT, padx=8)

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

        self.hand_container = tk.Frame(bottom_frame, bg="#1b4d3e", height=160) # 動態繪製手牌按鈕的容器
        self.hand_container.pack(fill=tk.X, padx=20)


    # ==========================================================================
    # PART 6: UI 畫面刷新與元件渲染 (Rendering)
    # ==============================================================================
    def refresh_ui(self, feedback_text: Optional[str] = None):
        """同步最新遊戲數據到畫面上所有標籤、進度條、魔法卡與手牌"""
        target = LEVEL_TARGETS[self.engine.level]                               # 取得當前關卡目標分
        self.lbl_level.config(text=f"LEVEL {self.engine.level} / 3")            # 更新關卡文字
        self.lbl_score.config(text=f"分數: {self.engine.score:.1f} / {target}") # 更新分數文字（保留1位小數）
        self.lbl_stats.config(
            text=f"已出牌手數: {self.engine.plays_used}（總計 {self.engine.total_plays}）  |  剩餘牌庫: {len(self.engine.deck)} 張"
        )

        # 重繪分數進度條
        self.progress_canvas.delete("all")                                      # 清除舊的進度條矩形
        ratio = min(1.0, self.engine.score / target) if target > 0 else 1.0     # 計算得分比例（上限 1.0）
        fill_w = int(320 * ratio)                                               # 換算成進度條像素寬度
        bar_color = "#f1c40f" if ratio >= 1.0 else "#2ecc71"                    # 達標變金色，未達標為綠色
        if fill_w > 0:
            self.progress_canvas.create_rectangle(0, 0, fill_w, 16, fill=bar_color, width=0)

        # 根據關卡切換頂部規則警示標籤顏色與內容
        if self.engine.level == 1:
            self.lbl_rule_badge.config(text="Level 1 規則：所有牌型依基礎分計算", bg="#27ae60")
        elif self.engine.level == 2:
            self.lbl_rule_badge.config(text="⚠️ Level 2 警告：單張僅 0.5 分", bg="#e67e22")
        else:
            self.lbl_rule_badge.config(text="🚨 Level 3 警告：單張 0 分（無效得分）！", bg="#c0392b")

        if feedback_text is not None:                                           # 若有傳入新的回饋訊息則更新橫幅
            self.lbl_feedback.config(text=feedback_text)

        self._render_magic_bar()                                                # 重新繪製魔法卡列
        self._render_hand()                                                     # 重新繪製手牌列
        self._update_preview()                                                  # 更新中央牌型預覽

    def _render_magic_bar(self):
        """清空並重新繪製玩家持有的魔法卡槽位"""
        for w in self.magic_bar.winfo_children():                               # 銷毀舊的魔法卡元件
            w.destroy()

        if not self.engine.owned_magics:                                        # 若尚未擁有任何魔法卡，顯示提示字
            tk.Label(
                self.magic_bar,
                text="（目前尚未獲得魔法卡，通過本關即可從 2 張隨機魔法卡中挑選 1 張）",
                font=("Arial", 10, "italic"), fg="#95a5a6", bg="#174235", pady=12
            ).pack(anchor="w")
            return

        for idx, m in enumerate(self.engine.owned_magics):                      # 逐一繪製每張持有的魔法卡
            is_consumable = m.mtype in (MagicType.SUIT_CHANGE, MagicType.DISCARD_REDRAW) # 判斷是否為消耗型
            is_active = is_consumable and m.uses > 0                            # 判斷消耗型目前是否還可使用

            # 決定卡片背景色：永久型為紫色、可用消耗型為亮橘色、已用完消耗型為深灰色
            bg_color = "#8e44ad" if not is_consumable else ("#d35400" if is_active else "#34495e")
            border_color = "#f1c40f" if is_active else "#7f8c8d"                # 可用消耗型加上金色外框提示

            card_frame = tk.Frame(
                self.magic_bar, bg=bg_color, padx=12, pady=8,
                highlightbackground=border_color, highlightthickness=2,
                cursor="hand2" if is_active else "arrow"
            )
            card_frame.pack(side=tk.LEFT, padx=(0, 12))

            lbl_title = tk.Label(card_frame, text=m.mtype.value, font=("Arial", 10, "bold"), fg="#ffffff", bg=bg_color)
            lbl_title.pack(anchor="w")

            lbl_badge = tk.Label(card_frame, text=m.short_badge(), font=("Arial", 10, "bold"), fg="#ffeaa7", bg=bg_color)
            lbl_badge.pack(anchor="w", pady=(2, 0))

            if is_consumable:                                                   # 若是消耗型，額外顯示點擊提示
                action_hint = "點擊發動 ▶" if is_active else "本關已用完"
                lbl_hint = tk.Label(card_frame, text=action_hint, font=("Arial", 9), fg="#dfe6e9", bg=bg_color)
                lbl_hint.pack(anchor="w", pady=(2, 0))
                if is_active:
                    # 將滑鼠左鍵點擊 (<Button-1>) 綁定到卡片框與內部所有文字上，確保點哪裡都能觸發
                    for widget in (card_frame, lbl_title, lbl_badge, lbl_hint):
                        widget.bind("<Button-1>", lambda e, i=idx: self.on_magic_clicked(i))

    def _render_hand(self):
        """清空並重新繪製玩家手牌，已選取的卡片會向上浮起"""
        for w in self.hand_container.winfo_children():                          # 銷毀舊的手牌按鈕
            w.destroy()

        inner = tk.Frame(self.hand_container, bg="#1b4d3e")                     # 建立置中內層容器
        inner.pack()

        n = len(self.engine.hand)                                               # 取得目前手牌總張數
        card_width = 5 if n > 10 else 6                                         # 手牌超過 10 張時自動縮小卡片寬度

        for i, card in enumerate(self.engine.hand):
            selected = i in self.selected_indices                               # 檢查第 i 張牌是否被玩家選中
            slot = tk.Frame(inner, bg="#1b4d3e")
            slot.pack(side=tk.LEFT, padx=4 if n <= 10 else 2)

            # 透過調整上下留白 (pady) 製造「選取時卡片往上浮起 22 像素」的視覺效果
            pad_top = 0 if selected else 22
            pad_bottom = 22 if selected else 0
            card_bg = "#fff9db" if selected else "#ffffff"                      # 選取時牌面變成淡米黃色
            highlight_col = "#f1c40f" if selected else "#bdc3c7"

            btn = tk.Button(
                slot,
                text=f"{card.rank_str}\n{SUIT_SYMBOLS[card.suit]}",              # 牌面分兩行顯示點數與花色符號
                font=("Arial", 16 if n <= 10 else 14, "bold"),
                fg=SUIT_COLORS[card.suit],                                      # 紅心/方塊為紅色字，黑桃/梅花為黑色字
                bg=card_bg,
                activebackground="#fff3bf",
                width=card_width,
                height=4,
                relief=tk.RAISED,
                bd=3 if selected else 1,                                        # 選取時邊框加粗
                highlightbackground=highlight_col,
                cursor="hand2",
                command=lambda idx=i: self.toggle_card(idx)                     # 點擊時切換該張牌的選取狀態
            )
            btn.pack(pady=(pad_top, pad_bottom))

    def _update_preview(self):
        """根據目前選取的手牌，即時在中央面板計算並顯示牌型與預估得分"""
        if not self.selected_indices:                                           # 若未選取任何牌
            self.lbl_preview_type.config(text="尚未選取手牌", fg="#ffffff")
            self.lbl_preview_score.config(text="點選下方 1 張、2 張（對子）或 5 張牌以預覽得分", fg="#bdc3c7")
            self.btn_play.config(state=tk.DISABLED, bg="#3d566e")               # 禁用「出牌」按鈕
            return

        selected_cards = [self.engine.hand[i] for i in sorted(self.selected_indices)]
        ht, base, final = self.engine.evaluate_selection(selected_cards)        # 呼叫引擎試算牌型與分數
        cards_text = " ".join(c.display_str for c in selected_cards)            # 組合選取牌面字串（如 "A♠ K♠"）

        if ht == HandType.INVALID:                                              # 若目前選取的組合不合法
            self.lbl_preview_type.config(text=f"已選 {len(selected_cards)} 張 [{cards_text}] ➔ 無效牌型", fg="#ff7675")
            self.lbl_preview_score.config(
                text="僅支援 1 張單張、2 張同點數對子，或 5 張（順子/同花/葫蘆/四條/同花順）", fg="#fab1a0"
            )
            self.btn_play.config(state=tk.DISABLED, bg="#3d566e")               # 禁用「出牌」按鈕防止誤按
        else:                                                                   # 若組合合法
            bonus_note = "（含魔法加成！）" if final != base else ""              # 若最終分與基礎分不同，標註有魔法加成
            self.lbl_preview_type.config(text=f"{ht.code} — {ht.zh_name}  [{cards_text}]", fg="#55efc4")
            self.lbl_preview_score.config(
                text=f"關卡基礎分: {base:.1f}   ➔   預估總得分: +{final:.1f} {bonus_note}", fg="#ffeaa7"
            )
            self.btn_play.config(state=tk.NORMAL, bg="#27ae60")                 # 啟用綠色「出牌」按鈕


    # ==========================================================================
    # PART 7: 玩家點擊與互動事件處理 (Event Handlers)
    # ==============================================================================
    def toggle_card(self, idx: int):
        """點擊手牌時，若已選取則取消選取，反之則加入選取集合"""
        if idx in self.selected_indices:
            self.selected_indices.remove(idx)
        else:
            self.selected_indices.add(idx)
        self._render_hand()                                                     # 重繪手牌浮起狀態
        self._update_preview()                                                  # 更新中央分數預覽

    def clear_selection(self):
        """一鍵取消所有已選取的手牌"""
        self.selected_indices.clear()
        self._render_hand()
        self._update_preview()

    def sort_hand(self, by: str):
        """整理手牌順序（by='rank' 依點數大到小；by='suit' 依花色分組）"""
        self.selected_indices.clear()                                           # 排序會改變索引位置，先清空選取
        if by == "rank":
            self.engine.hand.sort(key=lambda c: (c.rank, c.suit), reverse=True)
        else:
            self.engine.hand.sort(key=lambda c: (c.suit, -c.rank))
        self._render_hand()
        self._update_preview()

    def on_play_clicked(self):
        """按下「出牌」按鈕後的完整流程：出牌計分 -> 判斷過關 -> 判斷失敗"""
        if not self.selected_indices:
            return
        indices = sorted(self.selected_indices)
        ok, msg = self.engine.play_cards(indices)                               # 執行出牌邏輯
        if not ok:
            self.refresh_ui(msg)
            return

        self.selected_indices.clear()                                           # 清空選取狀態
        target = LEVEL_TARGETS[self.engine.level]                               # 取得本關目標分數

        # 狀況 A：得分達到或超過目標分數 -> 過關！
        if self.engine.score >= target:
            self.refresh_ui(f"🎉 {msg} — 達成 Level {self.engine.level} 目標分數！")
            if self.engine.level == 3:                                          # 若已通過第 3 關，宣告全破並重開
                messagebox.showinfo(
                    "恭喜通關！",
                    f"你已成功突破全部 3 道關卡！\n\n最終第 3 關得分：{self.engine.score:.1f} / {target}\n總出牌手數：{self.engine.total_plays} 手"
                )
                self.engine.reset_game()
                self.refresh_ui("新遊戲已開始！挑戰用更少的手數通關吧。")
            else:                                                               # 第 1 或第 2 關過關，開啟魔法卡二選一視窗
                self.open_magic_reward_modal()
            return

        # 狀況 B：手牌與牌堆全空，且分數仍未達標 -> 遊戲失敗
        if not self.engine.hand:
            self.refresh_ui("💀 手牌與牌庫皆已耗盡，未能達到目標分數。")
            messagebox.showwarning(
                "遊戲結束",
                f"無牌可出且未達到 Level {self.engine.level} 目標（{self.engine.score:.1f} / {target}）。\n點擊確定重新開始遊戲。"
            )
            self.engine.reset_game()
            self.refresh_ui("已重新開始新遊戲。")
            return

        # 狀況 C：尚未過關且仍有手牌 -> 繼續本關下一手
        self.refresh_ui(msg)

    def on_magic_clicked(self, magic_idx: int):
        """點擊上方可用的消耗型魔法卡時，檢查條件並發動效果"""
        magic = self.engine.owned_magics[magic_idx]
        if magic.uses <= 0:                                                     # 已用完則不反應
            return

        # 1. 發動 Suit Change（換花色）：要求玩家必須先在下方剛好選取 1 張牌
        if magic.mtype == MagicType.SUIT_CHANGE:
            if len(self.selected_indices) != 1:
                self.refresh_ui("⚠️ 使用「Suit Change」前，請先在下方點選【剛好 1 張】要變換花色的手牌！")
                return
            card_idx = next(iter(self.selected_indices))                        # 取出那唯一 1 張牌的索引
            self.open_suit_picker_modal(magic, card_idx)                        # 彈出 4 種花色選擇視窗

        # 2. 發動 Discard/Redraw（棄牌重抽）：要求玩家先選取至少 1 張手牌
        elif magic.mtype == MagicType.DISCARD_REDRAW:
            if not self.selected_indices:
                self.refresh_ui("⚠️ 使用「Discard/Redraw」前，請先在下方點選【至少 1 張】要洗回重抽的手牌！")
                return
            indices = sorted(self.selected_indices, reverse=True)
            returned_cards = [self.engine.hand.pop(i) for i in indices]         # 從手牌移除選取的牌
            self.engine.deck.extend(returned_cards)                             # 將這些牌放回剩餘牌堆
            random.shuffle(self.engine.deck)                                    # 重新洗牌
            drawn = 0
            while drawn < len(returned_cards) and self.engine.deck and len(self.engine.hand) < ABS_MAX_HAND:
                self.engine.hand.append(self.engine.deck.pop())                 # 從牌堆抽出等量新牌
                drawn += 1
            magic.uses = 0                                                      # 標記本關次數已消耗
            self.selected_indices.clear()
            self.refresh_ui(f"🔄 已發動 Discard/Redraw：將 {len(returned_cards)} 張牌洗回牌堆並重抽 {drawn} 張新牌！")


    # ==========================================================================
    # PART 8: 彈出式對話視窗 (Modals & Dialogs)
    # ==============================================================================
    def open_suit_picker_modal(self, magic: OwnedMagic, card_idx: int):
        """彈出「選擇新花色」子視窗 (Toplevel)"""
        card = self.engine.hand[card_idx]
        win = tk.Toplevel(self.root)                                            # 建立依附於主視窗的子視窗
        win.title("Suit Change - 選擇新花色")
        win.geometry("360x190")
        win.configure(bg="#1e272e")
        win.transient(self.root)                                                # 設定為浮動工具視窗（永遠顯示在主視窗上方）
        win.grab_set()                                                          # 鎖定焦點，在關閉此視窗前無法點擊後方主視窗

        tk.Label(
            win, text=f"將手牌 [{card.display_str}] 變更為哪種花色？",
            font=("Arial", 12, "bold"), fg="white", bg="#1e272e", pady=18
        ).pack()

        btn_row = tk.Frame(win, bg="#1e272e")
        btn_row.pack(pady=10)

        def choose(new_suit: str):
            """點擊花色按鈕後的回呼函式：修改卡片花色、消耗次數並關閉彈窗"""
            old_disp = card.display_str
            card.suit = new_suit                                                # 直接修改手牌物件的 suit 屬性
            magic.uses = 0                                                      # 標記本關次數已用完
            self.selected_indices.clear()
            win.destroy()                                                       # 關閉花色選擇彈窗
            self.refresh_ui(f"🎨 已發動 Suit Change：將 {old_disp} 變換為 {card.display_str}！")

        for s in ("C", "D", "H", "S"):                                          # 產生 ♣ ♦ ♥ ♠ 四顆花色按鈕
            tk.Button(
                btn_row, text=f"{SUIT_SYMBOLS[s]}\n{s}", font=("Arial", 14, "bold"),
                fg=SUIT_COLORS[s], bg="#ffffff", width=5, height=2, cursor="hand2",
                command=lambda suit=s: choose(suit)
            ).pack(side=tk.LEFT, padx=8)

    def open_magic_reward_modal(self):
        """過關後彈出「魔法卡二選一（或跳過）」獎勵視窗"""
        options = self.engine.generate_magic_choices()                          # 產生隨機魔法卡選項
        next_level = self.engine.level + 1
        if not options:                                                         # 若已集滿所有魔法卡，直接進入下一關
            self.engine.start_level(next_level)
            self.refresh_ui(f"已集滿所有種類魔法卡！進入 Level {next_level}。")
            return

        win = tk.Toplevel(self.root)
        win.title(f"Level {self.engine.level} 過關獎勵！")
        win.geometry("580x320")
        win.configure(bg="#12352b")
        win.transient(self.root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", lambda: None)                          # 攔截視窗右上角 X 關閉鈕，強制玩家選卡或按跳過

        tk.Label(
            win, text=f"🏆 恭喜通過 Level {self.engine.level}！請挑選一張新魔法卡：",
            font=("Arial", 14, "bold"), fg="#f1c40f", bg="#12352b", pady=16
        ).pack()

        cards_row = tk.Frame(win, bg="#12352b")
        cards_row.pack(expand=True, fill=tk.BOTH, padx=20)

        def pick(chosen: Optional[OwnedMagic]):
            """玩家選擇某張魔法卡或按跳過後，關閉視窗並啟動下一關"""
            if chosen is not None:
                self.engine.owned_magics.append(chosen)                         # 將選中的魔法卡加入持有清單
                note = f"獲得新魔法卡【{chosen.mtype.value}】！進入 Level {next_level}。"
            else:
                note = f"跳過魔法卡獎勵，進入 Level {next_level}。"
            win.destroy()
            self.engine.start_level(next_level)                                 # 初始化下一關牌堆與手牌
            self.refresh_ui(note)

        for opt in options:                                                     # 並排繪製兩個魔法卡選項框
            box = tk.Frame(
                cards_row, bg="#1e5631", padx=14, pady=14,
                highlightbackground="#2ecc71", highlightthickness=2
            )
            box.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=8)

            tk.Label(box, text=opt.mtype.value, font=("Arial", 13, "bold"), fg="#ffffff", bg="#1e5631").pack(anchor="w")
            tk.Label(
                box, text=opt.description(), font=("Arial", 11), fg="#dfe6e9", bg="#1e5631",
                wraplength=210, justify="left"                                  # wraplength 讓長文字自動換行
            ).pack(anchor="w", pady=(8, 14))

            tk.Button(
                box, text="選擇此魔法卡", font=("Arial", 11, "bold"),
                bg="#f1c40f", fg="#1e272e", cursor="hand2", command=lambda o=opt: pick(o)
            ).pack(side=tk.BOTTOM, fill=tk.X)

        tk.Button(
            win, text="跳過不選 (Skip)", font=("Arial", 10), bg="#7f8c8d", fg="white",
            padx=16, pady=5, cursor="hand2", command=lambda: pick(None)
        ).pack(pady=12)

    # ==========================================================================
    # 隱藏 Demo／開發者模式 (Hidden Demo / Debug Mode)
    # 快捷鍵：Ctrl + Shift + D。此面板不會出現在一般遊戲介面中。
    # ==========================================================================
    def toggle_debug_panel(self, event=None):
        """透過隱藏快捷鍵開啟／切回 Demo 面板。"""
        if self._debug_window is not None and self._debug_window.winfo_exists():
            self._debug_window.deiconify()
            self._debug_window.lift()
            self._debug_window.focus_force()
        else:
            self._open_debug_panel()
        return "break"

    def _open_debug_panel(self):
        """建立隱藏的 Demo 控制面板。"""
        win = tk.Toplevel(self.root)
        self._debug_window = win
        win.title("Demo Controls")
        win.geometry("650x720")
        win.minsize(610, 650)
        win.configure(bg="#172b24")
        win.transient(self.root)

        tk.Label(
            win, text="DEMO / DEVELOPER CONTROLS", font=("Arial", 15, "bold"),
            fg="#f1c40f", bg="#172b24", pady=10
        ).pack(fill=tk.X)
        tk.Label(
            win, text="此面板只供展示與測試使用；關閉視窗或再次按 Ctrl + Shift + D 即可返回。",
            font=("Arial", 9), fg="#dfe6e9", bg="#172b24"
        ).pack(pady=(0, 8))

        # --- 關卡控制 ---
        level_box = tk.LabelFrame(
            win, text="1. 關卡控制", font=("Arial", 10, "bold"),
            fg="#f1c40f", bg="#203c31", padx=10, pady=8
        )
        level_box.pack(fill=tk.X, padx=12, pady=5)
        level_var = tk.IntVar(value=self.engine.level)
        tk.Label(level_box, text="指定關卡：", fg="white", bg="#203c31").pack(side=tk.LEFT)
        tk.OptionMenu(level_box, level_var, 1, 2, 3).pack(side=tk.LEFT, padx=5)
        tk.Button(
            level_box, text="切換並重置該關", command=lambda: self.debug_set_level(level_var.get()),
            bg="#2980b9", fg="white", relief=tk.FLAT, padx=10
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            level_box, text="重置目前關卡", command=lambda: self.debug_set_level(self.engine.level),
            bg="#7f8c8d", fg="white", relief=tk.FLAT, padx=10
        ).pack(side=tk.LEFT, padx=5)

        # --- 手牌控制 ---
        hand_box = tk.LabelFrame(
            win, text="2. 手牌控制", font=("Arial", 10, "bold"),
            fg="#f1c40f", bg="#203c31", padx=10, pady=8
        )
        hand_box.pack(fill=tk.X, padx=12, pady=5)
        rank_var = tk.StringVar(value="A")
        suit_var = tk.StringVar(value="S")
        tk.Label(hand_box, text="新增指定牌：", fg="white", bg="#203c31").grid(row=0, column=0, sticky="w")
        tk.OptionMenu(hand_box, rank_var, "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A").grid(row=0, column=1, padx=4)
        tk.OptionMenu(hand_box, suit_var, "C", "D", "H", "S").grid(row=0, column=2, padx=4)
        tk.Button(
            hand_box, text="加入手牌", command=lambda: self.debug_add_card(rank_var.get(), suit_var.get()),
            bg="#27ae60", fg="white", relief=tk.FLAT, padx=10
        ).grid(row=0, column=3, padx=5)
        tk.Button(
            hand_box, text="移除目前選取牌", command=self.debug_remove_selected_cards,
            bg="#d35400", fg="white", relief=tk.FLAT, padx=8
        ).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0), padx=3)
        tk.Button(
            hand_box, text="清空手牌", command=self.debug_clear_hand,
            bg="#c0392b", fg="white", relief=tk.FLAT, padx=8
        ).grid(row=1, column=2, sticky="ew", pady=(8, 0), padx=3)
        tk.Button(
            hand_box, text="按手牌上限補滿", command=self.debug_refill_hand,
            bg="#2980b9", fg="white", relief=tk.FLAT, padx=8
        ).grid(row=1, column=3, sticky="ew", pady=(8, 0), padx=3)
        tk.Label(
            hand_box, text="提示：先在主畫面點選手牌，再按「移除目前選取牌」。",
            font=("Arial", 8), fg="#bdc3c7", bg="#203c31"
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(5, 0))

        # --- 牌庫控制 ---
        deck_box = tk.LabelFrame(
            win, text="3. 牌庫控制", font=("Arial", 10, "bold"),
            fg="#f1c40f", bg="#203c31", padx=10, pady=8
        )
        deck_box.pack(fill=tk.X, padx=12, pady=5)
        deck_count_var = tk.StringVar(value=str(len(self.engine.deck)))
        tk.Label(deck_box, text="設定剩餘牌庫張數：", fg="white", bg="#203c31").pack(side=tk.LEFT)
        tk.Entry(deck_box, textvariable=deck_count_var, width=7, justify="center").pack(side=tk.LEFT, padx=5)
        tk.Button(
            deck_box, text="套用張數", command=lambda: self.debug_set_deck_count(deck_count_var.get()),
            bg="#2980b9", fg="white", relief=tk.FLAT, padx=10
        ).pack(side=tk.LEFT, padx=5)
        tk.Label(
            deck_box, text="範圍：連手牌最多 52 張，會保留現有牌庫順序。",
            font=("Arial", 8), fg="#bdc3c7", bg="#203c31"
        ).pack(anchor="w", pady=(5, 0))

        # --- 魔法卡控制 ---
        magic_box = tk.LabelFrame(
            win, text="4. 魔法卡控制", font=("Arial", 10, "bold"),
            fg="#f1c40f", bg="#203c31", padx=10, pady=8
        )
        magic_box.pack(fill=tk.X, padx=12, pady=5)
        magic_names = [m.value for m in MagicType]
        magic_var = tk.StringVar(value=magic_names[0])
        upgrade_var = tk.StringVar(value="FLUSH")
        magic_rank_var = tk.StringVar(value="A")
        magic_suit_var = tk.StringVar(value="S")
        tk.Label(magic_box, text="指定魔法卡：", fg="white", bg="#203c31").grid(row=0, column=0, sticky="w")
        tk.OptionMenu(magic_box, magic_var, *magic_names).grid(row=0, column=1, columnspan=3, sticky="w", padx=4)
        tk.Label(magic_box, text="Hand Score Upgrade 加分牌型：", fg="white", bg="#203c31").grid(row=1, column=0, sticky="w", pady=(5, 0))
        upgrade_options = ["PAIR", "STRAIGHT", "FLUSH", "FULLHOUSE", "FOURKIND", "STRAIGHTFLUSH"]
        tk.OptionMenu(magic_box, upgrade_var, *upgrade_options).grid(row=1, column=1, sticky="w", padx=4, pady=(5, 0))
        tk.Label(magic_box, text="Multiplier 指定牌：", fg="white", bg="#203c31").grid(row=2, column=0, sticky="w", pady=(5, 0))
        tk.OptionMenu(magic_box, magic_rank_var, "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A").grid(row=2, column=1, sticky="w", padx=4, pady=(5, 0))
        tk.OptionMenu(magic_box, magic_suit_var, "C", "D", "H", "S").grid(row=2, column=2, sticky="w", padx=4, pady=(5, 0))
        tk.Button(
            magic_box, text="新增／替換指定魔法卡",
            command=lambda: self.debug_set_magic(magic_var.get(), upgrade_var.get(), magic_rank_var.get(), magic_suit_var.get()),
            bg="#8e44ad", fg="white", relief=tk.FLAT, padx=10
        ).grid(row=3, column=0, columnspan=2, sticky="ew", padx=3, pady=(8, 0))
        tk.Button(
            magic_box, text="清空全部魔法卡", command=self.debug_clear_magics,
            bg="#c0392b", fg="white", relief=tk.FLAT, padx=10
        ).grid(row=3, column=2, columnspan=2, sticky="ew", padx=3, pady=(8, 0))
        tk.Label(
            magic_box, text="同一種類只會保留一張；消耗型魔法卡會重設為本關可用 1 次。",
            font=("Arial", 8), fg="#bdc3c7", bg="#203c31"
        ).grid(row=4, column=0, columnspan=4, sticky="w", pady=(5, 0))

        # --- 快速通關 ---
        finish_box = tk.LabelFrame(
            win, text="5. 快速流程", font=("Arial", 10, "bold"),
            fg="#f1c40f", bg="#203c31", padx=10, pady=8
        )
        finish_box.pack(fill=tk.X, padx=12, pady=5)
        tk.Button(
            finish_box, text="⚡ 直接完成目前關卡",
            command=self.debug_complete_current_level,
            bg="#f39c12", fg="#1e272e", font=("Arial", 11, "bold"), relief=tk.FLAT, padx=12, pady=6
        ).pack(side=tk.LEFT, padx=4)
        tk.Label(
            finish_box, text="會直接達成目標分數，並沿用正常過關／魔法卡獎勵流程。",
            font=("Arial", 8), fg="#bdc3c7", bg="#203c31"
        ).pack(side=tk.LEFT, padx=6)

        tk.Button(
            win, text="關閉 Demo 面板", command=self._close_debug_panel,
            bg="#566573", fg="white", relief=tk.FLAT, padx=16, pady=5
        ).pack(pady=8)
        win.protocol("WM_DELETE_WINDOW", self._close_debug_panel)

    def _close_debug_panel(self):
        """關閉面板並清除視窗參照。"""
        if self._debug_window is not None:
            try:
                self._debug_window.destroy()
            except tk.TclError:
                pass
        self._debug_window = None

    def _refresh_after_debug(self, message: str):
        """清除手牌選取並刷新主畫面。"""
        self.selected_indices.clear()
        self.refresh_ui("[DEMO] " + message)

    def debug_set_level(self, level: int):
        """指定關卡並重置該關的分數、手數、牌庫與手牌；保留已持有魔法卡。"""
        if level not in LEVEL_TARGETS:
            messagebox.showerror("Demo Controls", "關卡編號必須是 1、2 或 3。", parent=self._debug_window)
            return
        self.engine.start_level(level)
        self._refresh_after_debug(f"已切換至 Level {level}，並重置本關。")

    def debug_add_card(self, rank_label: str, suit: str):
        """將指定撲克牌直接加入手牌。"""
        rank_map = {"J": 11, "Q": 12, "K": 13, "A": 14}
        rank = rank_map.get(rank_label, None)
        if rank is None:
            try:
                rank = int(rank_label)
            except (TypeError, ValueError):
                messagebox.showerror("Demo Controls", "無效的牌面點數。", parent=self._debug_window)
                return
        if len(self.engine.hand) >= ABS_MAX_HAND:
            messagebox.showwarning("Demo Controls", f"手牌已達絕對上限 {ABS_MAX_HAND} 張。", parent=self._debug_window)
            return
        if any(c.rank == rank and c.suit == suit for c in self.engine.hand):
            messagebox.showwarning("Demo Controls", "這張牌已經在目前手牌中。", parent=self._debug_window)
            return

        new_card = Card(rank, suit)
        # 若指定的牌仍在牌庫中，先從牌庫移除，避免同一張牌同時存在於手牌和牌庫。
        for i, card in enumerate(self.engine.deck):
            if card.rank == rank and card.suit == suit:
                self.engine.deck.pop(i)
                break
        self.engine.hand.append(new_card)
        self._refresh_after_debug(f"已將 {new_card.display_str} 加入手牌。")

    def debug_remove_selected_cards(self):
        """移除主畫面目前選取的手牌。"""
        if not self.selected_indices:
            messagebox.showinfo("Demo Controls", "請先在主畫面選取要移除的手牌。", parent=self._debug_window)
            return
        for i in sorted(self.selected_indices, reverse=True):
            if 0 <= i < len(self.engine.hand):
                self.engine.hand.pop(i)
        self._refresh_after_debug("已移除選取的手牌。")

    def debug_clear_hand(self):
        """清空目前所有手牌。"""
        self.engine.hand.clear()
        self._refresh_after_debug("已清空手牌。")

    def debug_refill_hand(self):
        """依目前手牌上限從牌庫補牌。"""
        self.engine.refill_hand()
        self._refresh_after_debug("已按目前手牌上限補牌。")

    def debug_set_deck_count(self, count_text: str):
        """設定牌庫剩餘張數；縮減時保留前段牌序，增加時補入洗亂的牌。"""
        try:
            target = int(count_text)
        except (TypeError, ValueError):
            messagebox.showerror("Demo Controls", "請輸入整數張數。", parent=self._debug_window)
            return

        max_count = DECK_CAPACITY - len(self.engine.hand)
        if target < 0 or target > max_count:
            messagebox.showerror(
                "Demo Controls", f"牌庫張數需介於 0 至 {max_count} 張（目前手牌 {len(self.engine.hand)} 張）。",
                parent=self._debug_window
            )
            return

        if target < len(self.engine.deck):
            self.engine.deck = self.engine.deck[:target]
        elif target > len(self.engine.deck):
            existing = {(c.rank, c.suit) for c in self.engine.deck}
            in_hand = {(c.rank, c.suit) for c in self.engine.hand}
            candidates = [
                Card(r, s)
                for s in ("C", "D", "H", "S")
                for r in range(2, 15)
                if (r, s) not in existing and (r, s) not in in_hand
            ]
            need = target - len(self.engine.deck)
            if need > len(candidates):
                messagebox.showerror("Demo Controls", "可補入的牌數不足，請降低目標張數。", parent=self._debug_window)
                return
            random.shuffle(candidates)
            self.engine.deck.extend(candidates[:need])
            random.shuffle(self.engine.deck)

        self._refresh_after_debug(f"牌庫剩餘張數已設定為 {len(self.engine.deck)}。")

    def debug_set_magic(self, magic_name: str, upgrade_name: str, rank_label: str, suit: str):
        """新增指定魔法卡；若已持有同類型，則替換其參數並重置使用次數。"""
        magic_type = next((m for m in MagicType if m.value == magic_name), None)
        if magic_type is None:
            messagebox.showerror("Demo Controls", "找不到指定的魔法卡類型。", parent=self._debug_window)
            return

        rank_map = {"J": 11, "Q": 12, "K": 13, "A": 14}
        rank = rank_map.get(rank_label)
        if rank is None:
            try:
                rank = int(rank_label)
            except (TypeError, ValueError):
                messagebox.showerror("Demo Controls", "Multiplier 點數設定無效。", parent=self._debug_window)
                return

        if magic_type == MagicType.HAND_SCORE_UPGRADE:
            try:
                hand_type = HandType[upgrade_name]
            except KeyError:
                messagebox.showerror("Demo Controls", "加分牌型設定無效。", parent=self._debug_window)
                return
            chosen = OwnedMagic(
                mtype=magic_type, uses=-1, param_hand_type=hand_type, param_amount=3
            )
        elif magic_type == MagicType.CARD_MULTIPLIER:
            chosen = OwnedMagic(
                mtype=magic_type, uses=-1, param_rank=rank, param_suit=suit
            )
        elif magic_type == MagicType.DRAW_BOOST:
            chosen = OwnedMagic(mtype=magic_type, uses=-1, param_draw_amount=2)
        else:
            chosen = OwnedMagic(mtype=magic_type, uses=1)

        existing_idx = next(
            (i for i, m in enumerate(self.engine.owned_magics) if m.mtype == magic_type), None
        )
        if existing_idx is None:
            self.engine.owned_magics.append(chosen)
            action = "新增"
        else:
            self.engine.owned_magics[existing_idx] = chosen
            action = "替換"

        # 即時更新 Draw Boost 對手牌上限的影響；只提高上限時會順便補滿新增加的空位。
        old_max = self.engine.current_max_hand
        boost = sum(
            m.param_draw_amount for m in self.engine.owned_magics
            if m.mtype == MagicType.DRAW_BOOST
        )
        self.engine.current_max_hand = min(ABS_MAX_HAND, START_MAX_HAND + boost)
        if self.engine.current_max_hand > old_max:
            self.engine.refill_hand()
        self._refresh_after_debug(f"{action}魔法卡：{chosen.description()}。")

    def debug_clear_magics(self):
        """清空所有已持有魔法卡，並更新手牌上限。"""
        self.engine.owned_magics.clear()
        self.engine.current_max_hand = START_MAX_HAND
        self._refresh_after_debug("已清空全部魔法卡；手牌上限恢復為 7 張。")

    def debug_complete_current_level(self):
        """直接將本關分數設為目標分，並沿用原有過關流程。"""
        target = LEVEL_TARGETS[self.engine.level]
        self.engine.score = float(target)
        self.selected_indices.clear()
        self.refresh_ui(f"⚡ [DEMO] 已直接達成 Level {self.engine.level} 目標分數！")

        if self.engine.level == 3:
            messagebox.showinfo(
                "Demo 通關",
                f"已直接完成全部 3 道關卡！\n\n最終第 3 關得分：{self.engine.score:.1f} / {target}\n總出牌手數：{self.engine.total_plays}",
                parent=self._debug_window
            )
            self.engine.reset_game()
            self.refresh_ui("[DEMO] 全部關卡完成，已自動開始新遊戲。")
        else:
            self.open_magic_reward_modal()

    def show_help_dialog(self):
        """彈出牌型計分表與魔法卡操作說明對話框"""
        help_text = (
            "【遊戲目標】\n"
            "用盡可能少的出牌手數達到各關目標分數（Level 1: 55 / Level 2: 60 / Level 3: 65）。\n\n"
            "【合法出牌與基礎分數】\n"
            "• 1 張 — SINGLE（單張）：1 分（Level 2 變 0.5 分，Level 3 變 0 分）\n"
            "• 2 張 — PAIR（同點數對子）：3 分\n"
            "• 5 張 — STRAIGHT（順子，支援 Q-K-A-2-3 頭尾相接）：8 分\n"
            "• 5 張 — FLUSH（同花）：10 分\n"
            "• 5 張 — FULLHOUSE（葫蘆 3+2）：12 分\n"
            "• 5 張 — FOURKIND（四條）：16 分\n"
            "• 5 張 — STRAIGHTFLUSH（同花順）：25 分\n\n"
            "【魔法卡使用方式】\n"
            "• 被動魔法（Hand Score Upgrade / Card Multiplier / Draw Boost）會自動生效。\n"
            "• 主動魔法（Suit Change / Discard/Redraw）請先在下方點選對應張數的手牌，再點擊上方橘色魔法卡發動。"
        )
        messagebox.showinfo("牌型與規則說明", help_text)

    def confirm_restart(self):
        """點擊重新開局時先跳出確認視窗，避免誤按"""
        if messagebox.askyesno("重新開局", "確定要放棄目前進度並從 Level 1 重新開始嗎？"):
            self.engine.reset_game()
            self.selected_indices.clear()
            self.refresh_ui("已重新開始新遊戲！")


# ==============================================================================
# PART 9: 程式進入點 (Main Entry Point)
# ==============================================================================
if __name__ == "__main__":                      # 確保此檔案是直接被執行，而非被其他程式 import
    root = tk.Tk()                              # 建立 Tkinter 應用程式主視窗
    app = CardGameGUI(root)                     # 建立遊戲介面實例並綁定主視窗
    root.mainloop()                             # 啟動事件監聽主迴圈，讓視窗保持開啟並回應滑鼠點擊