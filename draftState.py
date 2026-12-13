from api import ChampionEntry
from api import createChampionIds

RED = 0
BLUE = 1
DRAFT_ORDER = [
    (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"),
    (BLUE, "PICK"), (RED, "PICK"), (RED, "PICK"), (BLUE, "PICK"), (BLUE, "PICK"), (RED, "PICK"),
    (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"),
    (RED, "PICK"), (BLUE, "PICK"), (BLUE, "PICK"), (RED, "PICK"),
]

class DraftState:
    def __init__(self, champDict, teamSide: int = BLUE, bTop = None, bJg = None, bMid = None, bBot = None, bSup = None, rTop = None, rJg = None, rMid = None, rBot=None, rSup = None):
        self.champDict = champDict
        self.bTop = champDict[-1] if(bTop is None) else bTop
        self.bJg = champDict[-1] if(bJg is None) else bJg
        self.bMid = champDict[-1] if(bMid is None) else bMid
        self.bBot = champDict[-1] if(bBot is None) else bBot
        self.bSup = champDict[-1] if(bSup is None) else bSup
        self.rTop = champDict[-1] if(rTop is None) else rTop
        self.rJg = champDict[-1] if(rJg is None) else rJg
        self.rMid = champDict[-1] if(rMid is None) else rMid
        self.rBot = champDict[-1] if(rBot is None) else rBot
        self.rSup = champDict[-1] if(rSup is None) else rSup
        
        self.teamSide = teamSide
        self.bannedChamps = list()
        self.redPickedChamps = list()
        self.bluePickedChamps = list()
        self.step = 0

    def advanceState(self, champApiId):
        step = self.step
        side, action = DRAFT_ORDER[step]
        if(action == "BAN"):
            self.bannedChamps.append(champApiId)
        elif(action == "PICK" and side == BLUE):
            if champApiId not in set(self.bannedChamps, self.redPickedChamps, self.bluePickedChamps):
                self.bluePickedChamps.append(champApiId)
            else:
                print("Blue tried to pick champ that was banned or picked")
        elif(action == "PICK" and side == RED):
            if champApiId not in set(self.bannedChamps, self.redPickedChamps, self.bluePickedChamps):
                self.redPickedChamps.append(champApiId)
            else:
                print("Red tried to pick champ that was banned or picked")

        self.step += 1

