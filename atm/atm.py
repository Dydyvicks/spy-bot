"""Text model of the LabVIEW ATM state machine (CLD sample exam 100928D-01).
Function names mirror the project's subVIs."""
import csv, math, os, sys, tempfile
from enum import Enum, auto
from dataclasses import dataclass, field

class State(Enum):            # ATM States.ctl
    ENTER_ACCOUNT = auto(); ENTER_PIN = auto(); MAIN_MENU = auto()
    WITHDRAW = auto(); DEPOSIT = auto(); EXIT = auto()

@dataclass
class Account:                # ATM Account.ctl
    number: str; pin: str; name: str; balance: float

@dataclass
class ATMData:                # ATM Data.ctl (state-machine shift register)
    state: State = State.ENTER_ACCOUNT
    accounts: list = field(default_factory=list)
    current: Account | None = None
    message: str = "Enter account number"
    tries: int = 0
    locked: set = field(default_factory=set)   # accounts locked for this run

def get_main_menu():                       # Get Main Menu.vi -> ATM Menu.ctl
    """Each item: (label, side of screen, action)."""
    return [("Withdraw", "left", State.WITHDRAW), ("Deposit", "left", State.DEPOSIT),
            ("Balance", "right", "balance"), ("Exit", "right", State.EXIT)]

def get_menu_labels(menu): return [label for label, _, _ in menu]   # Get Menu Labels.vi

def get_pressed_button_index(labels, pressed):   # Get Pressed Button Index.vi (-1 = none)
    low = [l.lower() for l in labels]
    return low.index(pressed.lower()) if pressed.lower() in low else -1

def get_menu_action(menu, index):          # Get Menu Action.vi
    return menu[index][2] if index >= 0 else None

def get_accounts_file_path(): return "ATM accounts.txt"

def read_accounts(path):
    with open(path, newline="") as f:
        return [Account(n, p, nm, float(b)) for n, p, nm, b in csv.reader(f)]

def find_account(accounts, number):
    return next((a for a in accounts if a.number == number), None)

def update_account_balance(accounts, acct, delta, path):
    """Apply delta to the balance currently on disk (not our stale snapshot), persist
    atomically, then update memory. Not a lock: it narrows, not closes, the race
    between simultaneous sessions."""
    fresh = read_accounts(path)
    target = find_account(fresh, acct.number)
    if target is None: raise ValueError("account missing")
    new_balance = round(target.balance + delta, 2)
    if not math.isfinite(new_balance) or new_balance < 0:
        raise ValueError("balance out of range")
    target.balance = new_balance
    rows = [[a.number, a.pin, a.name, f"{a.balance:.2f}"] for a in fresh]
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)))
    try:
        with os.fdopen(fd, "w", newline="") as f:
            csv.writer(f).writerows(rows)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp): os.remove(tmp)
        raise
    for a in accounts:
        a.balance = next(x.balance for x in fresh if x.number == a.number)

def build_message(kind, text=""):   # Build ATM Message.vi (kind: info/error)
    return f"{'ERROR: ' if kind == 'error' else ''}{text}"

def step(d: ATMData, user_input: str, path=None) -> ATMData:
    """One iteration of the state machine."""
    path = path or get_accounts_file_path()
    s = d.state
    if s is State.ENTER_ACCOUNT:
        acct = find_account(d.accounts, user_input)
        if acct and acct.number in d.locked:
            d.message = build_message("error", "Account locked; contact the bank")
        elif acct: d.current, d.tries, d.state, d.message = acct, 0, State.ENTER_PIN, "Enter PIN"
        else: d.message = build_message("error", "Unknown account")
    elif s is State.ENTER_PIN:
        if user_input == d.current.pin:
            d.state, d.message = State.MAIN_MENU, f"Welcome {d.current.name}"
        else:
            d.tries += 1
            if d.tries >= 3:
                d.locked.add(d.current.number)
                d.current, d.state = None, State.ENTER_ACCOUNT
                d.message = build_message("error", "Too many attempts; card retained")
            else: d.message = build_message("error", "Wrong PIN")
    elif s is State.MAIN_MENU:           # Get Menu Action.vi: choice -> next state
        menu = get_main_menu(); labels = get_menu_labels(menu)
        action = get_menu_action(menu, get_pressed_button_index(labels, user_input))
        if action is State.WITHDRAW: d.state, d.message = action, "Amount to withdraw"
        elif action is State.DEPOSIT: d.state, d.message = action, "Amount to deposit"
        elif action == "balance": d.message = f"Balance: ${d.current.balance:.2f}"
        elif action is State.EXIT: d.state, d.message, d.current = State.ENTER_ACCOUNT, "Goodbye", None
        else: d.message = build_message("error", f"Choose one of {labels}")
    elif s in (State.WITHDRAW, State.DEPOSIT):
        try: amt = float(user_input)
        except ValueError: amt = float("nan")
        if not (math.isfinite(amt) and amt > 0):
            d.message = build_message("error", "Invalid amount"); return d
        if s is State.WITHDRAW and amt > d.current.balance:
            d.message = build_message("error", "Insufficient funds")
        else:
            sign = -1 if s is State.WITHDRAW else 1
            try:
                update_account_balance(d.accounts, d.current, sign * amt, path)
                d.message = f"New balance: ${d.current.balance:.2f}"
            except (ValueError, OSError):
                d.message = build_message("error", "Transaction failed; balance unchanged")
        d.state = State.MAIN_MENU
    return d

def main():
    d = ATMData(accounts=read_accounts(get_accounts_file_path()))
    while True:
        print(d.message)
        try: d = step(d, input("> ").strip())
        except EOFError: break

if __name__ == "__main__": main()
