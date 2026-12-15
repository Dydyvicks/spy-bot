import shutil, pathlib, atm
SRC = pathlib.Path(__file__).with_name("ATM accounts.txt")
def test_flow(tmp_path):
    p = str(tmp_path/"a.txt"); shutil.copy(SRC, p)
    d = atm.ATMData(accounts=atm.read_accounts(p))
    for i in ["9999","1001","0000","1234","withdraw","600","withdraw","100","deposit","25.5","exit"]:
        d = atm.step(d, i, p)
    assert atm.read_accounts(p)[0].balance == 425.5
    assert d.state is atm.State.ENTER_ACCOUNT
def test_lockout(tmp_path):
    p = str(tmp_path/"a.txt"); shutil.copy(SRC, p)
    d = atm.ATMData(accounts=atm.read_accounts(p))
    for i in ["1001","1","2","3"]: d = atm.step(d, i, p)
    assert d.state is atm.State.ENTER_ACCOUNT and d.current is None

def test_rejects_nonfinite(tmp_path):
    p = str(tmp_path/"a.txt"); shutil.copy(SRC, p)
    d = atm.ATMData(accounts=atm.read_accounts(p))
    for i in ["1001","1234","deposit","inf","deposit","nan","deposit","-5"]: d = atm.step(d, i, p)
    assert atm.read_accounts(p)[0].balance == 500.0
