"""Minimal Blackjack: a complete single-file Drafter project.

Rules: one 52-card deck per round, stand on soft 17, up to four hands,
double after splitting, no insurance/surrender, 3:2 for natural blackjack.
Run this file in Thonny after installing drafter and bakery.
"""

from dataclasses import dataclass
import random

from drafter import *
from bakery import assert_equal


# Global constants are permitted by the project requirements.
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9",
         "10", "J", "Q", "K")
SUITS = ("♠", "♥", "♦", "♣")
MAX_HANDS = 4  # Three total splits; a common casino blackjack house rule.


@dataclass
class Hand:
    """One playable hand, including its separate wager after a split."""
    cards: list[str]
    wager: int
    finished: bool
    doubled: bool
    from_split: bool
    outcome: str


@dataclass
class RoundRecord:
    """The permanent history of one completed blackjack round."""
    number: int
    player_cards: str
    dealer_cards: str
    total_wager: int
    outcome: str
    net: float
    ending_balance: float


@dataclass
class State:
    """All information that persists as the player navigates the site."""
    balance: float
    starting_balance: int
    target_balance: int
    wager: int
    round_num: int
    deck: list[str]
    dealer_cards: list[str]
    hands: list[Hand]
    active_hand: int
    history: list[RoundRecord]
    status: str
    message: str
    streak: int
    best_streak: int
    worst_streak: int
    animation: str
    animated_hand: int
    animated_card: int
    theme: str = "classic"
    screen: str = ""
    settings_starting: str = ""
    settings_target: str = ""
    settings_bet: str = ""


def fresh_state() -> State:
    """Create a new, independent game with no cards or round history."""
    return State(0.0, 0, 0, 0, 0, [], [], [], 0, [],
                 "home", "", 0, 0, 0, "none", 0, 0)


def money(amount: float) -> str:
    """Format credits as a currency amount, including half-credit payouts."""
    return f"${amount:,.2f}"


def make_deck() -> list[str]:
    """Return a newly shuffled standard deck of 52 distinct cards."""
    cards = []
    for suit in SUITS:
        for rank in RANKS:
            cards.append(rank + suit)
    random.shuffle(cards)
    return cards


def draw_card(state: State) -> str:
    """Take the top unused card from the current round's deck."""
    return state.deck.pop()


def card_value(card: str) -> int:
    """Return a card's value before adjusting aces for a whole hand."""
    rank = card[:-1]
    if rank == "A":
        return 11
    if rank in ["J", "Q", "K"]:
        return 10
    return int(rank)


def hand_total(cards: list[str]) -> int:
    """Count aces as 11 when possible, otherwise as 1 to avoid busting."""
    total = 0
    aces = 0
    for card in cards:
        total += card_value(card)
        if card[:-1] == "A":
            aces += 1
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total


def is_blackjack(hand: Hand) -> bool:
    """Identify an unsplit, two-card natural blackjack."""
    return (len(hand.cards) == 2 and hand_total(hand.cards) == 21
            and not hand.from_split)


def can_double(state: State, check_balance: bool = True) -> bool:
    """Allow doubling only on an untouched two-card hand with funds."""
    if state.status != "playing" or not state.hands:
        return False
    hand = state.hands[state.active_hand]
    return (not hand.finished and len(hand.cards) == 2
            and not hand.doubled
            and (not check_balance or state.balance >= hand.wager))


def can_split(state: State, check_balance: bool = True) -> bool:
    """Permit resplitting an active equal-value pair, up to four hands.

    After splitting aces the hands are automatically complete, so those
    aces cannot be resplit. This game matches cards by blackjack value:
    a king and queen may be split, just like two eights.
    """
    if state.status != "playing" or not state.hands:
        return False
    if len(state.hands) >= MAX_HANDS:
        return False
    hand = state.hands[state.active_hand]
    if hand.finished or hand.doubled or len(hand.cards) != 2:
        return False
    if hand.from_split and card_value(hand.cards[0]) == 11:
        return False  # No resplitting aces under this game's house rules.
    return (card_value(hand.cards[0]) == card_value(hand.cards[1])
            and (not check_balance or state.balance >= hand.wager))


def dealer_draws(state: State) -> None:
    """Draw until the dealer reaches 17, standing on all soft 17s."""
    while hand_total(state.dealer_cards) < 17:
        state.dealer_cards.append(draw_card(state))


def hand_result(hand: Hand, dealer_cards: list[str]) -> tuple[str, float]:
    """Return the result and gross payout for one player hand."""
    player_score = hand_total(hand.cards)
    dealer_score = hand_total(dealer_cards)
    dealer_blackjack = (len(dealer_cards) == 2 and dealer_score == 21)
    natural = is_blackjack(hand)

    if player_score > 21:
        return "BUST", 0.0
    if natural and dealer_blackjack:
        return "PUSH", float(hand.wager)
    if natural:
        return "BLACKJACK", hand.wager * 2.5
    if dealer_blackjack:
        return "LOSS", 0.0
    if dealer_score > 21 or player_score > dealer_score:
        return "WIN", float(hand.wager * 2)
    if player_score == dealer_score:
        return "PUSH", float(hand.wager)
    return "LOSS", 0.0


def hand_description(hand: Hand) -> str:
    """Describe cards and score for displaying a round in history."""
    return " ".join(hand.cards) + " (" + str(hand_total(hand.cards)) + ")"


def settle_round(state: State) -> Page:
    """Finish dealer play, pay all hands, and save an accurate round record."""
    # A natural blackjack is already final; everyone else needs dealer play.
    need_dealer = False
    for hand in state.hands:
        if hand_total(hand.cards) <= 21 and not is_blackjack(hand):
            need_dealer = True
    if need_dealer and hand_total(state.dealer_cards) != 21:
        dealer_draws(state)

    total_wager = 0
    payout = 0.0
    descriptions = []
    for hand in state.hands:
        outcome, winnings = hand_result(hand, state.dealer_cards)
        hand.outcome = outcome
        hand.finished = True
        payout += winnings
        total_wager += hand.wager
        descriptions.append(hand_description(hand) + " - " + outcome)

    state.balance += payout
    net = payout - total_wager
    state.round_num += 1

    if net > 0:
        round_outcome = "WIN"
        state.streak = max(0, state.streak) + 1
        state.best_streak = max(state.best_streak, state.streak)
    elif net < 0:
        round_outcome = "LOSS"
        state.streak = min(0, state.streak) - 1
        state.worst_streak = max(state.worst_streak, -state.streak)
    else:
        round_outcome = "EVEN"
        state.streak = 0

    state.history.append(RoundRecord(
        state.round_num, " | ".join(descriptions),
        " ".join(state.dealer_cards), total_wager, round_outcome,
        net, state.balance
    ))
    if net > 0:
        state.message = "Round won: +" + money(net)
    elif net < 0:
        state.message = "Round lost: -" + money(-net)
    else:
        state.message = "Round finished even."

    if state.balance >= state.target_balance:
        state.status = "won"
        return summary(state)
    if state.balance < 1:
        # Less than the minimum one-credit wager cannot fund another hand.
        state.status = "lost"
        return summary(state)
    state.status = "results"
    return result(state)


def finish_hand(state: State) -> Page:
    """Finish one hand and move to the next unfinished split hand.

    Any hand that already totals 21 is automatically complete. This also
    prevents the game from getting stuck when a resplit creates a 21.
    """
    state.hands[state.active_hand].finished = True
    next_hand = state.active_hand + 1
    while next_hand < len(state.hands):
        hand = state.hands[next_hand]
        if not hand.finished and hand_total(hand.cards) < 21:
            state.active_hand = next_hand
            state.animation = "none"
            state.message = "Now playing hand " + str(next_hand + 1) + "."
            return game(state)
        hand.finished = True
        next_hand += 1
    return reveal_dealer(state)


# ----- UI helpers: plain Drafter components, no HTML or JavaScript -----

def section(*items) -> Div:
    """Group related information in one restrained, reusable panel."""
    # *items lets each route pass any number of Drafter components.
    return Div(*items, classes="bj-panel")


def field(label_text: str, field_name: str, value: str) -> Div:
    """Build an accessible, consistently aligned labeled number input."""
    box = TextBox(field_name, value, "number", classes="bj-input",
                  min="1", step="1", inputmode="numeric")
    return Div(Label(label_text, box, classes="bj-field-label"), box,
               classes="bj-field")


def page_shell(state: State, subtitle: str, items: list) -> Page:
    """Center every screen within the same quiet, responsive page layout."""
    if subtitle != "SETTINGS":
        state.screen = subtitle
    header_items = [
        Div("♠", classes="bj-mark"),
        Div(Div("BLACKJACK", classes="bj-brand"),
            Div(subtitle, classes="bj-eyebrow"))
    ]
    # Do not interrupt automatic dealing and dealer-reveal timers.
    if subtitle != "SETTINGS" and state.status not in ["dealing", "revealing"]:
        header_items.append(Button("⚙ Settings", "settings",
                                   classes="bj-settings-button"))
    header = Row(*header_items, classes="bj-topbar")
    return Page(state, [Div(Div(
        header,
        Div(*items, classes="bj-main"),
        Div("A SIMPLE CARD GAME  /  PLAY WITH VIRTUAL CREDITS",
            classes="bj-footer"),
        classes="bj-app"
    ), classes="bj-screen bj-theme-" + state.theme)])


def stat(name: str, value: str) -> Div:
    """Render one evenly sized balance, target, or round indicator."""
    return Div(Div(name, classes="bj-stat-label"),
               Div(value, classes="bj-stat-value"),
               classes="bj-stat")


def status_bar(state: State) -> Div:
    """Show current available credits, the goal, and the round number."""
    number = state.round_num + 1
    if state.status in ["results", "won", "lost", "cashed"]:
        number = state.round_num
    return Div(
        stat("AVAILABLE", money(state.balance)),
        stat("TARGET", money(state.target_balance)),
        stat("ROUND", str(number).zfill(2)),
        classes="bj-stats"
    )

def card_tile(card: str, animate: bool = False,
              delay_ms: int = 0) -> Div:
    """Display one 3D card, optionally flipping to reveal its actual rank."""
    color = "#BA3546" if card[-1] in ["♥", "♦"] else "#183C32"
    front = Div(card, classes="flip-face flip-front",
                style_color=color)
    back = Div("♠", classes="flip-face flip-back")
    inner = Div(back, front, classes="flip-inner",
                style_animation_delay=str(delay_ms) + "ms")
    kind = "flip-card is-flipping" if animate else "flip-card"
    return Div(inner, classes=kind)


def hidden_card() -> Div:
    """Show a face-down dealer card without exposing its value in HTML."""
    return Div("♠", classes="flip-card face-down")


def cards_row(cards: list[str], hide_second: bool,
              animations: list[int]) -> Row:
    """Show cards, flipping only indices supplied by the caller.

    The animations list stores card indices to flip and is not the deck.
    """
    tiles = []
    for index, card in enumerate(cards):
        if hide_second and index == 1:
            tiles.append(hidden_card())
        else:
            flip = index in animations
            delay = 100 + index * 260
            tiles.append(card_tile(card, flip, delay))
    return Row(*tiles, classes="bj-cards")


def game_board(state: State, reveal: bool, animate: bool = True) -> Div:
    """Draw one centered green table with the dealer above player hands."""
    animation = state.animation if animate else "none"
    dealer_cards = state.dealer_cards
    shown_score = (str(hand_total(dealer_cards)) if reveal
                   else str(card_value(dealer_cards[0])) + " + ?")
    dealer_animations = []
    if animation == "deal":
        dealer_animations = [0]
    elif animation == "dealer":
        dealer_animations = list(range(1, len(dealer_cards)))

    dealer_heading = "DEALER  /  " + shown_score
    if state.status == "dealing":
        dealer_heading = "DEALER  /  ?"
    dealer_class = "bj-table-label"
    if animation == "dealer":
        dealer_class += " score-after-flip"
    delay = 800 + (len(dealer_cards) - 1) * 260 + 50
    dealer_area = Div(
        Div(dealer_heading, classes=dealer_class,
            style_animation_delay=str(delay) + "ms"),
        cards_row(dealer_cards, not reveal, dealer_animations),
        classes="bj-dealer"
    )

    player_areas = []
    for index, hand in enumerate(state.hands):
        title = "YOUR HAND" if len(state.hands) == 1 else "HAND " + str(index + 1)
        if not reveal and index == state.active_hand and len(state.hands) > 1:
            title += "  /  ACTIVE"
        score = "?" if state.status == "dealing" else str(hand_total(hand.cards))
        title += "  /  " + score
        animated = []
        if animation == "deal":
            animated = [0, 1]
        elif (animation == "split" and
              index in [state.animated_hand, state.animated_hand + 1]):
            animated = [1]
        elif (animation in ["hit", "double"] and
              index == state.animated_hand):
            animated = [state.animated_card]
        elif (animation == "dealer" and
              index == state.animated_hand and
              state.animated_card == len(hand.cards) - 1):
            animated = [state.animated_card]

        details = "Wager " + money(hand.wager)
        if hand.doubled:
            details += "  /  Doubled"
        if reveal and hand.outcome:
            details += "  /  " + hand.outcome
        kind = "bj-player-hand"
        if len(state.hands) > 1 and index == state.active_hand and not reveal:
            kind += " bj-hand-active"
        player_areas.append(Div(
            Div(title, classes="bj-table-label"),
            cards_row(hand.cards, False, animated),
            Div(details, classes="bj-hand-details"),
            classes=kind
        ))
    return Div(
        dealer_area,
        Div("✦", classes="bj-table-divider"),
        Div(*player_areas, classes="bj-player-hands"),
        classes="bj-table"
    )

# ----- Routes: each route returns a complete Drafter Page -----

@route
def dealing(state: State) -> Page:
    """Flip the initial cards before allowing the player to make a move."""
    if state.status != "dealing":
        return betting(state)
    return page_shell(state, "DEALING CARDS", [
        status_bar(state), game_board(state, False),
        section("Dealing your hand...",
                Timer(1400, "finish_deal", show=False))
    ])


@route
def finish_deal(state: State) -> Page:
    """Finish the deal animation, or reveal an immediate natural blackjack."""
    if state.status != "dealing":
        return betting(state)
    if (is_blackjack(state.hands[0]) or
            hand_total(state.dealer_cards) == 21):
        return reveal_dealer(state)
    state.status = "playing"
    state.animation = "none"
    return game(state)


@route
def reveal_dealer(state: State) -> Page:
    """Finish dealer draws and flip the concealed cards before settlement."""
    if state.status not in ["playing", "dealing"]:
        return betting(state)
    needs_draws = False
    for hand in state.hands:
        if hand_total(hand.cards) <= 21 and not is_blackjack(hand):
            needs_draws = True
    if needs_draws and hand_total(state.dealer_cards) != 21:
        dealer_draws(state)
    if state.animation not in ["hit", "double"]:
        state.animated_hand = -1
    state.status = "revealing"
    state.animation = "dealer"
    state.message = "Dealer reveals the hand..."
    return dealer_reveal_page(state)


@route
def dealer_reveal_page(state: State) -> Page:
    """Wait while the hole card and dealer's drawn cards turn face-up."""
    if state.status != "revealing":
        return betting(state)
    duration = 1600 + 250 * max(0, len(state.dealer_cards) - 2)
    return page_shell(state, "DEALER'S TURN", [
        status_bar(state), game_board(state, True),
        section("Dealer reveals the hand...",
                Timer(duration, "finish_reveal", show=False))
    ])


@route
def finish_reveal(state: State) -> Page:
    """Settle the round only after the dealer's reveal timer finishes."""
    if state.status != "revealing":
        return betting(state)
    state.animation = "none"
    return settle_round(state)


@route
def index(state: State, starting_credits: str = "",
          target_credits: str = "") -> Page:
    """Introduce the game and link to the dedicated rules page."""
    return page_shell(state, "THE CLASSIC TABLE GAME", [
        Div(
            Div("21", classes="bj-hero-number"),
            Header("Play your cards right.", 1, classes="bj-title"),
            Div("Beat the dealer, manage your credits, and work toward "
                "your target balance.", classes="bj-intro"),
            Div("One deck. Real wagers. Double down, split, and a "
                "3:2 natural blackjack payout.", classes="bj-muted"),
            Row(Button("Start game", "setup", classes="bj-btn-primary"),
                Button("How to play", "rules", classes="bj-btn-secondary"),
                classes="bj-buttons bj-centered-actions"),
            classes="bj-panel bj-hero"
        )
    ])


@route
def setup(state: State, starting_credits: str = "100",
          target_credits: str = "200") -> Page:
    """Let the player choose starting and target credit amounts."""
    state.status = "setup"
    return page_shell(state, "NEW GAME", [
        Div(
            Header("Set your goal", 2, classes="bj-section-title"),
            Div("Choose your starting credits and a balance to aim for.",
                classes="bj-muted"),
            Div(field("Starting credits", "starting_credits", starting_credits),
                field("Target credits", "target_credits", target_credits),
                classes="bj-form"),
            Div(state.message, classes="bj-error") if state.message else "",
            Row(Button("Continue", "start_game", classes="bj-btn-primary"),
                Button("Back", "index", classes="bj-btn-secondary"),
                classes="bj-buttons bj-form-actions"),
            classes="bj-panel bj-form-panel"
        )
    ])

@route
def start_game(state: State, starting_credits: str,
               target_credits: str) -> Page:
    """Validate setup inputs, then initialize credits and round counters."""
    # Input validation prevents the website from crashing on invalid text.
    try:
        initial = int(starting_credits)
        target = int(target_credits)
    except ValueError:
        state.message = "Enter whole numbers for both credit amounts."
        return setup(state)
    if initial < 2 or target <= initial:
        state.message = "Start with at least 2 credits; target must be higher."
        return setup(state)
    state.balance = float(initial)
    state.starting_balance = initial
    state.target_balance = target
    state.wager = 0
    state.round_num = 0
    state.deck = []
    state.dealer_cards = []
    state.hands = []
    state.active_hand = 0
    state.history = []
    state.streak = 0
    state.best_streak = 0
    state.worst_streak = 0
    state.animation = "none"
    state.animated_hand = 0
    state.animated_card = 0
    state.message = "Choose your first wager."
    state.status = "betting"
    return betting(state)


@route
def betting(state: State, bet_amount: str = "") -> Page:
    """Collect a wager and provide access to history or cash-out."""
    if state.status in ["won", "lost", "cashed"]:
        return summary(state)
    if state.status == "playing":
        return game(state)
    if state.status == "dealing":
        return dealing(state)
    if state.status == "revealing":
        return dealer_reveal_page(state)
    if state.status == "results":
        return result(state)
    return page_shell(state, "PLACE A WAGER", [
        status_bar(state),
        Div(
            Header("Place your bet", 2, classes="bj-section-title"),
            Div("Choose how many credits to risk on your next hand.",
                classes="bj-muted"),
            Div(field("Wager in credits", "bet_amount",
                      bet_amount or str(min(10, max(1, int(state.balance))))),
                classes="bj-form"),
            Div(state.message, classes="bj-message"),
            Row(Button("Deal cards", "place_bet", classes="bj-btn-primary"),
                Button("Round history", "history_page", classes="bj-btn-secondary"),
                classes="bj-buttons bj-form-actions"),
            Div(Button("Cash out", "cash_out", classes="bj-btn-text"),
                classes="bj-cash-out"),
            classes="bj-panel bj-form-panel"
        )
    ])

@route
def place_bet(state: State, bet_amount: str) -> Page:
    """Validate the wager, debit it, and deal two cards to each side."""
    if state.status != "betting":
        return betting(state)
    try:
        bet = int(bet_amount)
    except ValueError:
        state.message = "Your wager must be a whole number."
        return betting(state)
    if bet < 1 or bet > state.balance:
        state.message = "Wager at least 1 credit and no more than your balance."
        return betting(state)

    state.wager = bet
    state.balance -= bet
    state.deck = make_deck()
    state.dealer_cards = [draw_card(state), draw_card(state)]
    player_cards = [draw_card(state), draw_card(state)]
    state.hands = [Hand(player_cards, bet, False, False, False, "")]
    state.active_hand = 0
    state.status = "dealing"
    state.animation = "deal"
    state.animated_hand = 0
    state.animated_card = 1
    state.message = "Hit, stand, double down, or split if eligible."
    # The timer allows the initial cards to flip before gameplay begins.
    return dealing(state)


@route
def game(state: State) -> Page:
    """Keep all four moves visible, including unaffordable legal moves."""
    if state.status != "playing":
        return betting(state)
    return game_page(state)


def game_page(state: State, insufficient_funds: bool = False,
              animate: bool = True) -> Page:
    """Render the table, optionally playing a one-shot arcade error tone."""
    double_legal = can_double(state, False)
    split_legal = can_split(state, False)
    double_class = "bj-btn-action"
    split_class = "bj-btn-action"
    if double_legal and not can_double(state):
        double_class += " bj-unaffordable"
    if split_legal and not can_split(state):
        split_class += " bj-unaffordable"
    actions = Row(
        Button("Hit", "hit", classes="bj-btn-action"),
        Button("Stand", "stand", classes="bj-btn-action"),
        Button("Double down", "double_down", classes=double_class,
               disabled=not double_legal),
        Button("Split", "split_hand", classes=split_class,
               disabled=not split_legal),
        classes="bj-actions"
    )
    items = [
        status_bar(state), game_board(state, False,
                                      animate and not insufficient_funds),
        Div(Div("CHOOSE YOUR MOVE", classes="bj-actions-label"),
            actions, classes="bj-panel bj-move-panel")
    ]
    if insufficient_funds:
        # Drafter synthesizes this short square-wave buzz in the browser.
        items.append(Tone(145, duration=220, waveform="square",
                          volume=0.18, attack=8, release=45,
                          auto_play=True, show=False))
    return page_shell(state, "YOUR TURN", items)

@route
def hit(state: State) -> Page:
    """Give the active hand one card, ending it on 21 or a bust."""
    if state.status != "playing":
        return betting(state)
    hand = state.hands[state.active_hand]
    hand.cards.append(draw_card(state))
    state.animation = "hit"
    state.animated_hand = state.active_hand
    state.animated_card = len(hand.cards) - 1
    total = hand_total(hand.cards)
    if total >= 21:
        return finish_hand(state)
    state.message = "You drew a card. Total: " + str(total) + "."
    return game(state)


@route
def stand(state: State) -> Page:
    """Keep the current cards and move to another hand or the dealer."""
    if state.status != "playing":
        return betting(state)
    state.animation = "none"
    return finish_hand(state)


@route
def double_down(state: State) -> Page:
    """Double this hand's stake, draw exactly one card, and finish it."""
    if can_double(state, False) and not can_double(state):
        return game_page(state, True)
    if not can_double(state):
        state.message = "You cannot double this hand right now."
        return game(state)
    hand = state.hands[state.active_hand]
    state.balance -= hand.wager
    hand.wager *= 2
    hand.doubled = True
    hand.cards.append(draw_card(state))
    state.animation = "double"
    state.animated_hand = state.active_hand
    state.animated_card = len(hand.cards) - 1
    return finish_hand(state)


@route
def split_hand(state: State) -> Page:
    """Split the active pair, including pairs formed by earlier splits.

    Each new hand receives one of the paired cards and one new card.
    The new hand is inserted directly after its parent, so the player
    completes hands from left to right. Every split debits a full wager.
    """
    if can_split(state, False) and not can_split(state):
        return game_page(state, True)
    if not can_split(state):
        state.message = "That hand cannot be split right now."
        return game(state)

    position = state.active_hand
    first = state.hands[position]
    second_card = first.cards[1]
    first.cards = [first.cards[0], draw_card(state)]
    first.from_split = True
    second = Hand([second_card, draw_card(state)], first.wager,
                  False, False, True, "")
    state.hands.insert(position + 1, second)
    state.balance -= first.wager
    state.animation = "split"
    state.animated_hand = position
    state.animated_card = 1
    state.message = "Split complete. " + str(len(state.hands)) + " hands in play."

    # Split aces get only one new card per ace and may not be resplit.
    if first.cards[0][:-1] == "A":
        first.finished = True
        second.finished = True
        return reveal_dealer(state)

    # A 21 obtained on a split is a normal 21, not a natural blackjack.
    # It automatically stands rather than allowing another card.
    if hand_total(first.cards) == 21:
        return finish_hand(state)
    return game(state)


@route
def result(state: State) -> Page:
    """Show the settled hand, the result, and post-round actions."""
    if state.status in ["won", "lost", "cashed"]:
        return summary(state)
    if state.status != "results":
        return betting(state)
    return page_shell(state, "ROUND COMPLETE", [
        status_bar(state), game_board(state, True),
        Div(Header(state.message, 2, classes="bj-result-title"),
            Row(Button("Next round", "new_round", classes="bj-btn-primary"),
                Button("History", "history_page", classes="bj-btn-secondary"),
                Button("Cash out", "cash_out", classes="bj-btn-secondary"),
                classes="bj-buttons bj-centered-actions"),
            classes="bj-panel bj-result-panel")
    ])

@route
def new_round(state: State) -> Page:
    """Clear the old hands, preserve winnings, and reopen betting."""
    if state.status != "results":
        return betting(state)
    state.deck = []
    state.dealer_cards = []
    state.hands = []
    state.active_hand = 0
    state.wager = 0
    state.animation = "none"
    state.status = "betting"
    state.message = "Choose a wager for round " + str(state.round_num + 1) + "."
    return betting(state)


@route
def cash_out(state: State, bet_amount: str = "") -> Page:
    """End between rounds; optional bet_amount accepts the betting form."""
    if state.status not in ["betting", "results"]:
        return betting(state)
    state.status = "cashed"
    state.message = "You chose to cash out."
    return summary(state)


@route
def summary(state: State) -> Page:
    """Summarize the session and count the stored RoundRecord outcomes."""
    if state.status not in ["won", "lost", "cashed"]:
        return betting(state)
    wins = 0
    losses = 0
    evens = 0
    for record in state.history:
        if record.outcome == "WIN":
            wins += 1
        elif record.outcome == "LOSS":
            losses += 1
        else:
            evens += 1
    if state.status == "won":
        title = "Goal achieved."
    elif state.status == "lost":
        title = "Out of credits."
    else:
        title = "You cashed out."
    return page_shell(state, "SESSION SUMMARY", [
        Div(Header(title, 1, classes="bj-title"),
            Div("FINAL BALANCE", classes="bj-stat-label"),
            Div(money(state.balance), classes="bj-final-balance"),
            Div("Started with " + money(state.starting_balance) +
                "  /  Target " + money(state.target_balance),
                classes="bj-muted"),
            classes="bj-panel bj-summary-hero"),
        Div(stat("ROUNDS", str(state.round_num)),
            stat("WINS", str(wins)),
            stat("LOSSES", str(losses)),
            stat("EVEN", str(evens)),
            stat("BEST WIN STREAK", str(state.best_streak)),
            stat("BEST LOSS STREAK", str(state.worst_streak)),
            stat("NET CHANGE", money(state.balance - state.starting_balance)),
            classes="bj-summary-stats"),
        Div(Row(Button("Round history", "history_page",
                       classes="bj-btn-secondary"),
                Button("Play again", "reset_game", classes="bj-btn-primary"),
                classes="bj-buttons bj-centered-actions"),
            classes="bj-panel bj-summary-buttons")
    ])


@route
def history_page(state: State, bet_amount: str = "") -> Page:
    """List completed round records in a horizontally scrollable table."""
    rows = []
    # Required meaningful loop over a list of dataclass instances.
    for record in state.history:
        rows.append([str(record.number), record.player_cards,
                     record.dealer_cards, money(record.total_wager),
                     record.outcome, money(record.net),
                     money(record.ending_balance)])
    if rows:
        content = Div(Table(rows, ["#", "Your cards", "Dealer", "Wager",
                                   "Result", "Net", "Balance"]),
                      classes="bj-history-scroll")
    else:
        content = Div("No rounds played yet.", classes="bj-muted")

    if state.status == "playing":
        return_route = "game"
    elif state.status == "results":
        return_route = "result"
    elif state.status in ["won", "lost", "cashed"]:
        return_route = "summary"
    else:
        return_route = "betting"
    return page_shell(state, "YOUR SESSION", [
        Div(Header("Round history", 2, classes="bj-section-title"),
            content,
            Div(Button("Back", return_route, classes="bj-btn-secondary"),
                classes="bj-history-back"),
            classes="bj-panel")
    ])


@route
def rules(state: State) -> Page:
    """Present the game rules on a standalone page linked from home."""
    return page_shell(state, "HOW TO PLAY", [
        Div(
            Header("The rules of blackjack", 2, classes="bj-section-title"),
            Div("Your objective is to beat the dealer without going over 21.",
                classes="bj-intro"),
            Div(Header("Card values", 3, classes="bj-rule-title"),
                Div("Number cards are worth their face value. J, Q, and K "
                    "are worth 10. An ace counts as 1 or 11.", classes="bj-muted"),
                classes="bj-rule"),
            Div(Header("Your moves", 3, classes="bj-rule-title"),
                Div("HIT — Take another card. STAND — Finish your hand. "
                    "DOUBLE DOWN — Match your wager, take one card, then stand. "
                    "SPLIT — Turn an equal-valued two-card hand into two "
                    "separate hands, even after an earlier split, if you can "
                    "afford another wager.",
                    classes="bj-muted"), classes="bj-rule"),
            Div(Header("Winning and payouts", 3, classes="bj-rule-title"),
                Div("A normal win pays 1:1, and ties return the wager. "
                    "A natural blackjack (an original ace plus a ten-value "
                    "card) pays 3:2. A 21 after splitting isn't natural. "
                    "The dealer checks for a natural blackjack before play.",
                    classes="bj-muted"), classes="bj-rule"),
            Div(Header("Dealer and house rules", 3, classes="bj-rule-title"),
                Div("The dealer draws below 17 and stands on every 17, "
                    "including soft 17. You can resplit matching pairs up to "
                    "four hands total (three splits), if you can fund each bet. "
                    "Split aces get only one extra card each and cannot be "
                    "resplit. Double down after splitting is allowed. A fresh "
                    "52-card deck is shuffled each round. There is no "
                    "surrender or insurance.",
                    classes="bj-muted"), classes="bj-rule"),
            Div(Button("Back to home", "index", classes="bj-btn-secondary"),
                classes="bj-rule-back"),
            classes="bj-panel bj-rules-panel")
    ])

@route
def reset_game(state: State) -> Page:
    """Discard the old session and return to the welcome screen."""
    new_state = fresh_state()
    new_state.theme = state.theme
    return index(new_state)


# ----- Appearance settings (no changes to the current game) -----

@route
def settings(state: State, starting_credits: str = "",
             target_credits: str = "", bet_amount: str = "") -> Page:
    """Remember unsubmitted form values when opening the theme settings."""
    if state.status in ["dealing", "revealing"]:
        return betting(state)
    state.settings_starting = starting_credits
    state.settings_target = target_credits
    state.settings_bet = bet_amount
    return settings_page(state)


def settings_page(state: State) -> Page:
    """Show four theme choices, with the current choice clearly marked."""
    choices = []
    for name, label, destination in [
        ("classic", "Classic Casino", "theme_classic"),
        ("midnight", "Midnight Blue", "theme_midnight"),
        ("crimson", "Crimson", "theme_crimson"),
        ("obsidian", "Obsidian", "theme_obsidian")
    ]:
        chosen = state.theme == name
        choices.append(Button(label + (" ✓" if chosen else ""),
                              destination,
                              classes="bj-theme-choice bj-swatch-" + name,
                              disabled=chosen))
    return page_shell(state, "SETTINGS", [
        Div(Header("Color theme", 2, classes="bj-section-title"),
            Div("Choose the look of your table.", classes="bj-muted"),
            Div(*choices, classes="bj-theme-options"),
            Button("Back", "settings_back", classes="bj-btn-primary"),
            classes="bj-panel bj-form-panel bj-theme-panel")
    ])


@route
def theme_classic(state: State) -> Page:
    state.theme = "classic"
    return settings_page(state)


@route
def theme_midnight(state: State) -> Page:
    state.theme = "midnight"
    return settings_page(state)


@route
def theme_crimson(state: State) -> Page:
    state.theme = "crimson"
    return settings_page(state)


@route
def theme_obsidian(state: State) -> Page:
    state.theme = "obsidian"
    return settings_page(state)


@route
def settings_back(state: State) -> Page:
    """Return to the exact screen, preserving credits, cards and form values."""
    if state.screen == "NEW GAME":
        return setup(state, state.settings_starting,
                     state.settings_target)
    if state.screen == "PLACE A WAGER":
        return betting(state, state.settings_bet)
    if state.screen == "YOUR TURN" and state.status == "playing":
        return game_page(state, animate=False)
    if state.screen == "ROUND COMPLETE":
        return result(state)
    if state.screen == "SESSION SUMMARY":
        return summary(state)
    if state.screen == "YOUR SESSION":
        return history_page(state)
    if state.screen == "HOW TO PLAY":
        return rules(state)
    return index(state)


# ----- Unit tests (one or more for every route, where practical) -----

def run_tests() -> None:
    """Exercise pure rules and each route using independent test states."""
    assert_equal(len(make_deck()), 52)
    assert_equal(len(set(make_deck())), 52)
    assert_equal(hand_total(["A♠", "9♣"]), 20)
    assert_equal(hand_total(["A♠", "9♣", "8♦"]), 18)
    assert_equal(hand_total(["A♠", "A♥", "9♣"]), 21)
    assert_equal(is_blackjack(Hand(["A♠", "K♦"], 10,
                                   False, False, False, "")), True)
    assert_equal(is_blackjack(Hand(["A♠", "K♦"], 10,
                                   False, False, True, "")), False)
    assert_equal(hand_result(Hand(["A♠", "K♦"], 10,
                                  False, False, False, ""),
                             ["9♣", "8♥"]), ("BLACKJACK", 25.0))
    assert_equal(hand_result(Hand(["10♠", "8♦"], 10,
                                  False, False, False, ""),
                             ["9♣", "9♥"]), ("PUSH", 10.0))

    # Home and setup page routes.
    s = fresh_state()
    assert_equal(len(index(s).content) > 0, True)
    assert_equal(setup(s).state.status, "setup")

    # Starting the game, including an invalid setup input.
    s = fresh_state()
    start_game(s, "100", "200")
    assert_equal(s.status, "betting")
    assert_equal(s.target_balance, 200)
    assert_equal(s.balance, 100.0)
    assert_equal(len(betting(s).content) > 0, True)
    bad = fresh_state()
    start_game(bad, "abc", "200")
    assert_equal(bad.status, "setup")

    # Place-bet is shuffled: test invariants and the timed dealing route.
    place_bet(s, "10")
    assert_equal(s.wager, 10)
    assert_equal(len(s.deck), 48)
    assert_equal(len(s.hands), 1)
    assert_equal(s.status, "dealing")
    assert_equal(len(dealing(s).content) > 0, True)
    finish_deal(s)
    assert_equal(s.status in ["playing", "revealing"], True)

    # Test the live game route with a deterministic two-card situation.
    s = fresh_state()
    s.status = "playing"
    s.balance = 90
    s.target_balance = 200
    s.wager = 10
    s.hands = [Hand(["10♠", "9♦"], 10, False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    s.deck = ["5♣"]
    assert_equal(len(game(s).content) > 0, True)
    hit(s)
    assert_equal(s.status, "revealing")
    assert_equal(s.balance, 90.0)
    assert_equal(s.round_num, 0)
    finish_reveal(s)
    assert_equal(s.hands[0].outcome, "BUST")
    assert_equal(s.worst_streak, 1)
    assert_equal(s.round_num, 1)
    assert_equal(len(result(s).content) > 0, True)
    new_round(s)
    assert_equal(s.status, "betting")
    assert_equal(len(s.hands), 0)

    # Test stand and correct 1:1 win payment.
    s = fresh_state()
    s.status = "playing"
    s.balance = 90
    s.target_balance = 200
    s.hands = [Hand(["K♠", "Q♦"], 10, False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    stand(s)
    assert_equal(s.status, "revealing")
    finish_reveal(s)
    assert_equal(s.balance, 110.0)
    assert_equal(s.history[0].outcome, "WIN")
    assert_equal(s.best_streak, 1)
    assert_equal(s.worst_streak, 0)

    # Test double down: one extra wager and exactly one extra card.
    s = fresh_state()
    s.status = "playing"
    s.balance = 90
    s.target_balance = 200
    s.hands = [Hand(["5♠", "6♥"], 10, False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    s.deck = ["2♣"]
    assert_equal(can_double(s), True)
    double_down(s)
    assert_equal(s.hands[0].wager, 20)
    assert_equal(len(s.hands[0].cards), 3)
    assert_equal(s.balance, 80.0)

    # Test split, including the second hand's independently paid wager.
    s = fresh_state()
    s.status = "playing"
    s.balance = 80
    s.target_balance = 200
    s.hands = [Hand(["8♠", "8♥"], 20,
                    False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    s.deck = ["2♣", "3♦"]
    assert_equal(can_split(s), True)
    split_hand(s)
    assert_equal(len(s.hands), 2)
    assert_equal(s.balance, 60.0)
    assert_equal(s.hands[0].from_split, True)

    # Resplit into four hands, starting with a pair and drawing a new pair.
    s = fresh_state()
    s.status = "playing"
    s.balance = 90
    s.target_balance = 200
    s.hands = [Hand(["8♠", "8♥"], 10, False, False, False, "")]
    s.dealer_cards = ["10♦", "7♠"]
    # draw_card pops from the right; the initial split deals two eights.
    s.deck = ["3♠", "2♥", "5♣", "4♥", "8♣", "8♦"]
    split_hand(s)
    assert_equal(len(s.hands), 2)
    assert_equal(can_split(s), True)
    assert_equal(s.hands[0].cards, ["8♠", "8♦"])
    split_hand(s)
    assert_equal(len(s.hands), 3)
    assert_equal(s.balance, 70.0)
    # Play through the first two hands, then resplit the third hand.
    stand(s)
    stand(s)
    assert_equal(s.active_hand, 2)
    assert_equal(can_split(s), True)
    split_hand(s)
    assert_equal(len(s.hands), 4)
    assert_equal(s.balance, 60.0)
    assert_equal(can_split(s), False)
    assert_equal([hand.wager for hand in s.hands], [10, 10, 10, 10])
    stand(s)
    stand(s)
    assert_equal(s.status, "revealing")
    finish_reveal(s)
    assert_equal(s.round_num, 1)
    assert_equal(s.history[0].total_wager, 40)
    assert_equal(s.balance, 60.0 + sum(
        hand_result(hand, s.dealer_cards)[1] for hand in s.hands))

    # A matching mixed face pair also qualifies, but aces cannot resplit.
    s = fresh_state()
    s.status = "playing"
    s.balance = 50
    s.hands = [Hand(["K♠", "Q♦"], 10, False, False, False, "")]
    assert_equal(can_split(s), True)
    s.hands = [Hand(["A♠", "A♦"], 10, False, False, True, "")]
    assert_equal(can_split(s), False)

    # A doubled or finished hand cannot be split, even if still a pair.
    s.hands = [Hand(["8♠", "8♥"], 10, False, True, True, "")]
    assert_equal(can_split(s), False)
    s.hands[0].doubled = False
    s.hands[0].finished = True
    assert_equal(can_split(s), False)

    # Legal but unaffordable moves must leave the hand and credits intact.
    s = fresh_state()
    s.status = "playing"
    s.balance = 4
    s.hands = [Hand(["8♠", "8♥"], 10, False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    s.deck = ["2♣", "3♦"]
    game(s)
    assert_equal(can_double(s, False), True)
    assert_equal(can_split(s, False), True)
    assert_equal(can_double(s), False)
    assert_equal(can_split(s), False)
    double_down(s)
    split_hand(s)
    assert_equal(s.balance, 4)
    assert_equal(s.deck, ["2♣", "3♦"])
    assert_equal(len(s.hands), 1)
    assert_equal(s.hands[0].cards, ["8♠", "8♥"])
    assert_equal(s.hands[0].wager, 10)
    assert_equal(s.status, "playing")
    assert_equal(s.animation, "none")
    # Only otherwise-legal actions qualify for the sound.
    s.hands[0].cards = ["8♠", "7♥"]
    assert_equal(can_split(s, False), False)
    s.hands[0].cards.append("2♣")
    assert_equal(can_double(s, False), False)
    # An exactly affordable wager is permitted.
    s.hands[0].cards = ["8♠", "8♥"]
    s.balance = 10
    assert_equal(can_double(s), True)
    assert_equal(can_split(s), True)

    # Theme settings do not change the current hand, deck or balance.
    game(s)
    settings(s)
    theme_midnight(s)
    assert_equal(s.theme, "midnight")
    theme_crimson(s)
    assert_equal(s.theme, "crimson")
    theme_obsidian(s)
    assert_equal(s.theme, "obsidian")
    theme_classic(s)
    assert_equal(s.theme, "classic")
    theme_midnight(s)
    settings_back(s)
    assert_equal(s.screen, "YOUR TURN")
    assert_equal(s.status, "playing")
    assert_equal(s.balance, 10)
    assert_equal(s.hands[0].cards, ["8♠", "8♥"])
    assert_equal(s.deck, ["2♣", "3♦"])
    assert_equal(reset_game(s).state.theme, "midnight")
    s = fresh_state()
    setup(s)
    settings(s, "150", "400")
    settings_back(s)
    assert_equal(s.screen, "NEW GAME")
    assert_equal(s.settings_starting, "150")
    assert_equal(s.settings_target, "400")
    start_game(s, "150", "400")
    settings(s, bet_amount="35")
    settings_back(s)
    assert_equal(s.screen, "PLACE A WAGER")
    assert_equal(s.settings_bet, "35")
    assert_equal(s.balance, 150.0)

    # Dealer reveal routes must wait before settlement and not pay early.
    s = fresh_state()
    s.status = "playing"
    s.balance = 90
    s.target_balance = 200
    s.hands = [Hand(["10♠", "8♦"], 10,
                    False, False, False, "")]
    s.dealer_cards = ["10♣", "7♥"]
    reveal_dealer(s)
    assert_equal(s.status, "revealing")
    assert_equal(s.round_num, 0)
    assert_equal(len(dealer_reveal_page(s).content) > 0, True)
    finish_reveal(s)
    assert_equal(s.round_num, 1)
    assert_equal(s.status, "results")

    # Round history, cash-out, final summary, rules and reset routes.
    assert_equal(len(history_page(s).content) > 0, True)
    assert_equal(len(rules(s).content) > 0, True)
    s.status = "betting"
    cash_out(s)
    assert_equal(s.status, "cashed")
    assert_equal(len(summary(s).content) > 0, True)
    assert_equal(reset_game(s).state.status, "home")


# ----- Lightweight CSS animation: still a single Python file -----
# The 3D flip is declarative CSS, not JavaScript. Drafter's documented
# add_website_css injects it when the website starts. CSS is beyond the
# course's core Python concepts, so each animation is explained here.
FLIP_CSS = """
.flip-card {
    width: 64px;
    height: 82px;
    position: relative;
    perspective: 650px;
    flex-shrink: 0;
}
.flip-inner {
    position: relative;
    width: 100%;
    height: 100%;
    transform-style: preserve-3d;
    transform: rotateY(180deg);
}
.flip-face {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    border-radius: 7px;
    border: 1px solid #DCE6E0;
    font-size: 19px;
    font-weight: bold;
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
}
.flip-front { background: #FFFFFF; transform: rotateY(180deg); }
.flip-back {
    color: #E8F2E9;
    background: repeating-linear-gradient(45deg, #456F59 0 7px,
                #305743 7px 14px);
    font-size: 24px;
}
.flip-card.face-down {
    display: flex;
    align-items: center;
    justify-content: center;
    background: repeating-linear-gradient(45deg, #456F59 0 7px,
                #305743 7px 14px);
    border: 1px solid #DCE6E0;
    border-radius: 7px;
    box-sizing: border-box;
    color: #E8F2E9;
    font-size: 24px;
}
.flip-card.is-flipping .flip-inner {
    animation: show-blackjack-card 700ms ease-in-out both;
}
@keyframes show-blackjack-card {
    0% { transform: rotateY(0deg); }
    100% { transform: rotateY(180deg); }
}
.score-after-flip {
    animation: show-blackjack-score 350ms ease-out 1200ms both;
}
.score-after-deal {
    animation: show-blackjack-score 250ms ease-out 1050ms both;
}
@keyframes show-blackjack-score {
    0% { opacity: 0; }
    100% { opacity: 1; }
}
@media (prefers-reduced-motion: reduce) {
    .flip-card.is-flipping .flip-inner { animation: none; }
    .score-after-flip, .score-after-deal { animation: none; }
}
"""



# Styling is deliberately separate from the game rules. The design remains
# in this one .py file. These are ordinary CSS selectors; no JavaScript is used.
# "classes" attaches a selector to a Drafter component. :disabled only styles
# actual disabled buttons (Drafter's documented disabled=True argument).
DESIGN_CSS = """
/* Normalize the browser's default spacing on both localhost and GitHub Pages. */
html { width: 100%; min-width: 0; }
body { margin: 0; min-height: 100vh; background: #F5F7F4; }
#drafter-root--, .drafter-body-- { width: 100%; min-width: 0; }
.bj-app {
    width: 100%; max-width: 1080px; margin: 0 auto;
    padding: 32px 28px 50px;
    box-sizing: border-box; color: #21352C;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
    font-size: 15px; line-height: 1.55;
}
.bj-app *, .bj-app *::before, .bj-app *::after { box-sizing: border-box; }
.bj-main { width: 100%; min-width: 0; }
.bj-topbar { display: flex; align-items: center; gap: 12px; margin-bottom: 25px; }
.bj-mark { color: #1C533F; font-size: 32px; font-weight: 900; line-height: 1; }
.bj-brand { font-size: 15px; letter-spacing: 2.5px; font-weight: 800; line-height: 1.1; }
.bj-eyebrow { margin-top: 4px; color: #8A9990; font-size: 10px;
    font-weight: 700; letter-spacing: 2.3px; }
.bj-footer { margin-top: 28px; text-align: center; color: #98A79D;
    font-size: 10px; font-weight: 700; letter-spacing: 1.3px; }
.bj-panel { background: #FFFFFF; padding: 27px 30px; border: 1px solid #E5EBE5;
    border-radius: 14px; margin-bottom: 15px; box-shadow: 0 3px 13px #21392D07; }
.bj-title { font-size: 30px; font-weight: 800; letter-spacing: -0.9px;
    line-height: 1.22; margin: 0 0 14px; color: #153F2D; }
.bj-section-title { font-size: 23px; font-weight: 750; line-height: 1.25;
    margin: 0 0 10px; letter-spacing: -0.6px; color: #153F2D; }
.bj-intro { font-size: 17px; line-height: 1.7; color: #3E594A; margin: 0 0 12px; }
.bj-muted { color: #708177; font-size: 14px; line-height: 1.75; }
.bj-message { color: #73897B; font-size: 13px; margin: 7px 0 18px; }
.bj-error { color: #B13D47; font-size: 13px; margin-top: 14px; }
.bj-hero { text-align: center; max-width: 810px; margin: 0 auto 15px; padding: 51px 42px 56px; }
.bj-hero-number { font-size: 78px; font-weight: 850; line-height: 1.2;
    letter-spacing: -7px; color: #255E47; margin-bottom: 12px; }
.bj-hero .bj-muted { margin-bottom: 25px; }
.bj-app button { appearance: none; -webkit-appearance: none;
    border: 1px solid #D4E0D8; background: #FFFFFF; color: #1B4B37;
    font: inherit; font-size: 14px; font-weight: 700; line-height: 1.25;
    padding: 12px 18px; border-radius: 9px; cursor: pointer;
    transition: background-color .16s, border-color .16s, color .16s;
    white-space: normal; }
.bj-app button:hover:not(:disabled) { background: #ECF3ED; border-color: #BAD0C0; }
.bj-app button.bj-btn-primary { color: #FFFFFF; background: #205541; border-color: #205541; }
.bj-app button.bj-btn-primary:hover:not(:disabled) {
    color: #FFFFFF; background: #16442F; border-color: #16442F; }
.bj-app button.bj-btn-text { border: 0; background: transparent;
    color: #88998E; font-size: 12px; padding: 8px 10px; }
.bj-app button:disabled { cursor: not-allowed; background: #F0F3F0 !important;
    color: #AAB5AD !important; border-color: #E4E9E5 !important;
    box-shadow: none; opacity: .78; }
.bj-buttons { display: flex; gap: 10px; flex-wrap: wrap; }
.bj-centered-actions { justify-content: center; }
.bj-form-panel { width: 100%; max-width: 540px; margin: 0 auto 15px; padding: 38px 44px 30px; }
.bj-form { display: flex; flex-direction: column; gap: 19px; margin: 29px 0 19px; }
.bj-field { display: flex; flex-direction: column; gap: 7px; width: 100%; }
.bj-field-label { color: #496253; font-size: 13px; font-weight: 750; }
.bj-app input.bj-input { display: block; width: 100%; min-width: 0; max-width: 100%;
    height: 49px; padding: 12px 14px; border: 1px solid #D5E0D7;
    border-radius: 8px; outline: none; background: #FBFCFA;
    color: #233E2C; font: inherit; font-size: 17px; }
.bj-app input.bj-input:focus { border-color: #347B57;
    box-shadow: 0 0 0 3px #2A735518; background: #FFFFFF; }
.bj-form-actions { justify-content: flex-start; align-items: stretch; margin-top: 18px; }
.bj-form-actions button:first-child { flex: 1 1 175px; }
.bj-cash-out { text-align: center; margin-top: 15px; }
.bj-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    border: 1px solid #E5EBE5; border-radius: 12px; overflow: hidden;
    margin-bottom: 15px; background: #FFFFFF; }
.bj-stat { padding: 17px 18px 19px; border-right: 1px solid #EAF0EA; }
.bj-stat:last-child { border-right: 0; }
.bj-stat-label { font-size: 10px; font-weight: 800; letter-spacing: 1.65px;
    color: #8C9D91; margin-bottom: 4px; }
.bj-stat-value { font-size: 21px; font-weight: 800; color: #224A34; overflow-wrap: anywhere;
    letter-spacing: -0.5px; }
.bj-table { width: 100%; min-width: 0; background: #1D4A38; border-radius: 14px; min-height: 347px;
    padding: 31px 22px 26px; color: #FAFDF9; text-align: center;
    display: flex; flex-direction: column; align-items: stretch;
    justify-content: center; margin-bottom: 15px; }
.bj-table-label { color: #C4DDCD; font-size: 11px; font-weight: 800;
    letter-spacing: 1.4px; margin-bottom: 13px; text-align: center; }
.bj-cards { display: flex; justify-content: center; gap: 9px; flex-wrap: wrap; }
.bj-dealer { display: flex; flex-direction: column; align-items: center; }
.bj-table-divider { color: #679783; text-align: center; margin: 19px 0 14px;
    font-size: 15px; letter-spacing: 2px; }
.bj-player-hands { display: flex; flex-wrap: wrap; justify-content: center;
    align-items: stretch; gap: 10px; }
.bj-player-hand { min-width: min(190px, 100%); flex: 1 1 205px; padding: 10px 12px 6px;
    border: 1px solid transparent; border-radius: 11px; }
.bj-hand-active { border-color: #57917B; background: #ffffff09; }
.bj-hand-details { color: #C9DCCF; font-size: 12px; margin-top: 12px; }
.bj-table .flip-card { width: clamp(48px, 6vw, 62px); height: clamp(66px, 8vw, 84px); }
.bj-table .flip-face { font-size: 20px; }
.bj-move-panel { padding: 20px 23px 22px; }
.bj-actions-label { color: #85988B; font-size: 10px; font-weight: 800;
    letter-spacing: 1.7px; margin-bottom: 13px; text-align: center; }
.bj-actions { display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 9px; width: 100%; }
.bj-actions button { width: 100%; min-width: 0; min-height: 46px; }
.bj-result-panel { text-align: center; padding: 28px 16px; }
.bj-result-title { font-size: 21px; margin: 0 0 21px; color: #214A35; }
.bj-summary-hero { text-align: center; padding: 37px 25px; }
.bj-final-balance { font-size: 43px; font-weight: 850; letter-spacing: -1.2px;
    color: #205A40; margin: 3px 0 8px; }
.bj-summary-stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    border: 1px solid #E5EBE5; background: #FFFFFF; border-radius: 13px;
    margin-bottom: 15px; overflow: hidden; }
.bj-summary-stats .bj-stat { border-bottom: 1px solid #EAF0EA; }
.bj-summary-buttons { text-align: center; padding: 18px; }
.bj-history-scroll { overflow-x: auto; margin-top: 24px; }
.bj-history-scroll table { width: 100%; border-collapse: collapse; min-width: 630px; }
.bj-history-scroll th, .bj-history-scroll td { font-size: 12px;
    border-bottom: 1px solid #EDF1ED; padding: 11px 8px; text-align: left; }
.bj-history-back { margin-top: 24px; }
.bj-rule { padding: 17px 0; border-bottom: 1px solid #ECF0ED; }
.bj-rule-title { margin: 0 0 6px; font-size: 15px; color: #214B34; }
.bj-rules-panel { max-width: 810px; margin: 0 auto 15px; padding: 32px 40px; }
.bj-rule-back { margin-top: 24px; }
/* Split hands stay in neat pairs on tablets instead of a 3 + 1 layout. */
@media (max-width: 980px) {
    .bj-player-hand { flex: 1 1 calc(50% - 10px); }
}
@media (max-width: 650px) {
    .bj-player-hand { min-width: 0; flex: 1 1 100%; }
}
/* The buttons move into two columns before their labels become cramped. */
@media (max-width: 760px) {
    .bj-actions { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 600px) {
    .bj-app { padding: 20px 12px 32px; }
    .bj-topbar { margin-bottom: 18px; }
    .bj-panel { padding: 20px 17px; }
    .bj-form-panel { padding: 24px 20px; }
    .bj-hero { padding: 39px 22px; }
    .bj-title { font-size: 25px; }
    .bj-stats .bj-stat { padding: 14px 9px; }
    .bj-stat-value { font-size: 16px; }
    .bj-stat-label { font-size: 9px; letter-spacing: 1px; }
    .bj-table { padding: 24px 12px; }
    .bj-actions { gap: 8px; }
    .bj-summary-stats { grid-template-columns: repeat(2, minmax(0,1fr)); }
    .bj-rules-panel { padding: 24px 19px; }
}
@media (prefers-reduced-motion: reduce) {
    .bj-app button { transition: none; }
}
"""

# Extra presentation rules are kept here rather than in a separate file.
RESPONSIVE_THEME_CSS = """
/* Drafter's outer site/form can reserve columns for the development UI
   even when it is hidden. Give the game the whole browser viewport. */
html, body {
    width: 100%; max-width: none; margin: 0; padding: 0;
}
#drafter-root--, #drafter-shadow-host--, #drafter-site--,
#drafter-form--, #drafter-frame--, #drafter-body-- {
    display: block !important;
    width: 100% !important;
    min-width: 0 !important;
    max-width: none !important;
    margin: 0 !important;
    padding: 0 !important;
    border: 0 !important;
    box-sizing: border-box !important;
    flex: 1 1 100% !important;
    grid-column: 1 / -1 !important;
}
#drafter-site-- {
    grid-template-columns: minmax(0, 1fr) !important;
}
#drafter-site-- .drafter-padding-h--,
#drafter-site-- .drafter-padding-v-- {
    display: none !important;
}
/* Center the entire game, not just the cards inside the left column.
   A minimum height (rather than a fixed height) allows long pages to scroll. */
.bj-screen {
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-sizing: border-box;
}
.bj-screen .bj-app {
    width: 100%;
    max-width: 1200px;
    margin-inline: auto;
}

/* Theme variables stay inside the app; the original green is the default. */
.bj-screen {
    --page: #F5F7F4; --panel: #FFFFFF; --ink: #21352C;
    --heading: #153F2D; --accent: #205541; --accent-hover: #16442F;
    --on-accent: #FFFFFF; --muted: #617568; --line: #E5EBE5;
    --soft: #ECF3ED; --input: #FBFCFA; --felt: #1D4A38;
    --felt-text: #C4DDCD; --felt-line: #679783;
    --back-a: #456F59; --back-b: #305743;
    --error: #B13D47;
    width: 100%; min-height: 100vh; min-height: 100dvh;
    background: var(--page);
}
.bj-theme-midnight {
    --page: #101B36; --panel: #182846; --ink: #EAF2FF;
    --heading: #CDE5FF; --accent: #91C8FF; --accent-hover: #B7DCFF;
    --on-accent: #10233E; --muted: #A9BED8; --line: #3B5374;
    --soft: #273C5C; --input: #14223B; --felt: #234779;
    --felt-text: #E0ECFF; --felt-line: #91C8FF;
    --back-a: #406BA3; --back-b: #2B4D7E; --error: #FFADB5;
}
.bj-theme-crimson {
    --page: #2E1018; --panel: #451B26; --ink: #FFF2ED;
    --heading: #FFE1D4; --accent: #F2C2A0; --accent-hover: #FFD8B9;
    --on-accent: #39131D; --muted: #E1B8BB; --line: #74404C;
    --soft: #60303C; --input: #351520; --felt: #782B3D;
    --felt-text: #FFE5D9; --felt-line: #F2C2A0;
    --back-a: #A34B60; --back-b: #6D293D; --error: #FFADB5;
}
.bj-theme-obsidian {
    --page: #151515; --panel: #242424; --ink: #F4F0E7;
    --heading: #F6E3AD; --accent: #D4AF37; --accent-hover: #F0CE64;
    --on-accent: #211B0E; --muted: #C0BBAE; --line: #505050;
    --soft: #383838; --input: #1B1B1B; --felt: #333333;
    --felt-text: #F4E7C0; --felt-line: #D4AF37;
    --back-a: #626262; --back-b: #414141; --error: #FFADB5;
}
.bj-screen .bj-app { color: var(--ink); }
.bj-screen .bj-panel, .bj-screen .bj-stats, .bj-screen .bj-summary-stats {
    background: var(--panel); border-color: var(--line);
}
.bj-screen .bj-mark, .bj-screen .bj-title, .bj-screen .bj-section-title,
.bj-screen .bj-hero-number, .bj-screen .bj-stat-value,
.bj-screen .bj-result-title, .bj-screen .bj-final-balance,
.bj-screen .bj-rule-title { color: var(--heading); }
.bj-screen .bj-muted, .bj-screen .bj-message, .bj-screen .bj-intro,
.bj-screen .bj-eyebrow, .bj-screen .bj-footer, .bj-screen .bj-field-label,
.bj-screen .bj-stat-label, .bj-screen .bj-actions-label { color: var(--muted); }
.bj-screen .bj-error { color: var(--error); }
.bj-screen .bj-stat, .bj-screen .bj-rule,
.bj-screen .bj-history-scroll td, .bj-screen .bj-history-scroll th {
    border-color: var(--line);
}
.bj-screen .bj-app button {
    background: var(--panel); border-color: var(--line); color: var(--heading);
}
.bj-screen .bj-app button:hover:not(:disabled) {
    background: var(--soft); border-color: var(--accent);
}
.bj-screen .bj-app button.bj-btn-primary {
    color: var(--on-accent); background: var(--accent); border-color: var(--accent);
}
.bj-screen .bj-app button.bj-btn-primary:hover:not(:disabled) {
    color: var(--on-accent); background: var(--accent-hover);
    border-color: var(--accent-hover);
}
.bj-screen .bj-app button.bj-btn-text { background: transparent; color: var(--muted); }
.bj-screen .bj-app button:disabled,
.bj-screen .bj-app button.bj-unaffordable {
    background: var(--soft) !important; color: var(--muted) !important;
    border-color: var(--line) !important; opacity: .65; box-shadow: none;
    cursor: not-allowed;
}
.bj-screen .bj-app input.bj-input {
    background: var(--input); border-color: var(--line); color: var(--ink);
}
.bj-screen .bj-app input.bj-input:focus { border-color: var(--accent); }
.bj-screen .bj-table { background: var(--felt); }
.bj-screen .bj-table-label, .bj-screen .bj-hand-details { color: var(--felt-text); }
.bj-screen .bj-table-divider { color: var(--felt-line); }
.bj-screen .bj-hand-active { border-color: var(--felt-line); }
.bj-screen .flip-back, .bj-screen .flip-card.face-down {
    background: repeating-linear-gradient(45deg, var(--back-a) 0 7px,
                var(--back-b) 7px 14px);
}
.bj-topbar { width: 100%; }
.bj-app button.bj-settings-button {
    margin-left: auto; padding: 7px 12px; font-size: 12px; flex-shrink: 0;
}
.bj-theme-options {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px; margin: 20px 0;
}
.bj-screen .bj-app button.bj-theme-choice {
    min-height: 52px; border: 1px solid #A8B8AE;
}
.bj-screen .bj-app button.bj-swatch-classic { background: #205541; color: #FFFFFF; }
.bj-screen .bj-app button.bj-swatch-midnight { background: #234779; color: #FFFFFF; }
.bj-screen .bj-app button.bj-swatch-crimson { background: #782B3D; color: #FFFFFF; }
.bj-screen .bj-app button.bj-swatch-obsidian { background: #333333; color: #F6E3AD; }
.bj-screen .bj-app button.bj-theme-choice:hover:not(:disabled) { filter: brightness(1.15); }
.bj-screen .bj-app button.bj-theme-choice:disabled {
    opacity: 1; cursor: default; border: 2px solid var(--accent) !important;
}

/* Size the actual content using viewport HEIGHT, not only width.
   Leave normal scrolling available for long history/rules or tiny windows. */
@media (min-width: 761px) {
    .bj-player-hands { flex-wrap: nowrap; }
    .bj-player-hand { flex: 1 1 0; min-width: 0; }
    .bj-player-hand .bj-cards { flex-wrap: nowrap; gap: 4px; }
    .bj-player-hand .flip-card { flex-shrink: 1; min-width: 20px; }
}
@media (max-height: 850px) and (min-width: 761px) {
    .bj-app { padding: 14px 24px 12px; line-height: 1.35; }
    .bj-topbar { margin-bottom: 12px; }
    .bj-footer { margin-top: 10px; font-size: 9px; }
    .bj-panel, .bj-stats, .bj-table, .bj-summary-stats { margin-bottom: 9px; }
    .bj-panel { padding: 15px 20px; }
    .bj-stat { padding: 9px 14px 10px; }
    .bj-stat-label { margin-bottom: 2px; }
    .bj-stat-value { font-size: 19px; }
    .bj-table { min-height: 0; padding: 15px 14px 12px; }
    .bj-table-label { margin-bottom: 6px; }
    .bj-table-divider { margin: 7px 0 3px; }
    .bj-player-hands { gap: 6px; }
    .bj-player-hand { padding: 5px 6px 3px; }
    .bj-hand-details { margin-top: 5px; font-size: 11px; }
    .bj-table .flip-card {
        width: clamp(35px, 7.5vh, 58px);
        height: clamp(45px, 10vh, 76px);
    }
    .bj-table .flip-face { font-size: clamp(12px, 2.4vh, 19px); }
    .bj-move-panel { padding: 10px 15px 12px; }
    .bj-actions-label { margin-bottom: 6px; }
    .bj-actions button { min-height: 37px; padding: 8px 10px; }
    .bj-result-panel { padding: 12px 15px; }
    .bj-result-title { margin-bottom: 10px; font-size: 18px; }
    .bj-form-panel { padding: 20px 30px; }
    .bj-form { gap: 10px; margin: 13px 0 10px; }
    .bj-app input.bj-input { height: 40px; padding: 8px 10px; }
    .bj-form-actions, .bj-cash-out { margin-top: 10px; }
    .bj-message { margin: 5px 0 9px; }
    .bj-hero { padding: 24px 32px; }
    .bj-hero-number { font-size: 60px; margin-bottom: 6px; }
    .bj-summary-hero { padding: 18px 20px; }
    .bj-final-balance { font-size: 35px; }
    .bj-summary-buttons { padding: 10px; }
}
@media (max-height: 610px) and (min-width: 761px) {
    .bj-app { padding: 8px 18px 6px; }
    .bj-footer { display: none; }
    .bj-topbar { margin-bottom: 6px; }
    .bj-stat { padding: 6px 10px; }
    .bj-table { padding: 8px 10px; }
    .bj-table-divider { margin: 4px 0 0; }
    .bj-table-label { margin-bottom: 4px; }
    .bj-table .flip-card { height: clamp(37px, 9vh, 56px); }
    .bj-move-panel { padding: 7px 10px; }
    .bj-actions button { min-height: 32px; padding: 5px 8px; }
}
"""

run_tests()
set_website_style("none")
set_website_framed(False)
hide_debug_information()
add_website_css(FLIP_CSS + DESIGN_CSS + RESPONSIVE_THEME_CSS)
set_website_title("Blackjack | Simple Table")
start_server(fresh_state())


