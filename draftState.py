from api import ChampionEntry
from api import createChampionIds

RED = 0
BLUE = 1

class DraftState:
    def __init__(self, bTop = None, bJg = None, bMid = None, bBot = None, bSup = None, rTop = None, rJg = None, rMid = None, rBot=None, rSup = None):
        self.champDict = createChampionIds()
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
        
        self.sideToMove = BLUE
        self.bannedChamps = list()
        self.redPickedChamps = list()
        self.bluePickedChamps = list()
