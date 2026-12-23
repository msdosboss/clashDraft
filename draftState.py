import json
import itertools
import torch
import math
from api import ChampionEntry
from api import createChampionIds
from scout import loadGlobalPickRate
from scout import loadScoutReport
from scout import mapToRoles

RED = 0
BLUE = 1
DRAFT_ORDER = [
    (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"),
    (BLUE, "PICK"), (RED, "PICK"), (RED, "PICK"), (BLUE, "PICK"), (BLUE, "PICK"), (RED, "PICK"),
    (RED, "BAN"), (BLUE, "BAN"), (RED, "BAN"), (BLUE, "BAN"),
    (RED, "PICK"), (BLUE, "PICK"), (BLUE, "PICK"), (RED, "PICK"),
]

class DraftState:
    def __init__(self, champDict, allyChampPool: dict, nameToChampEntry: dict = None, allySide: int = BLUE, bTop = None, bJg = None, bMid = None, bBot = None, bSup = None, rTop = None, rJg = None, rMid = None, rBot=None, rSup = None):
        self.champDict = champDict
        if(nameToChampEntry is None):
            self.nameToChampEntry = {v.name: v for v in champDict.values()}
        else:
            self.nameToChampEntry = nameToChampEntry
        self.blueTeam = {
            "Top" : champDict[-1] if(bTop is None) else bTop,
            "Jungle" : champDict[-1] if(bJg is None) else bJg,
            "Mid" : champDict[-1] if(bMid is None) else bMid,
            "Bot" : champDict[-1] if(bBot is None) else bBot,
            "Sup" : champDict[-1] if(bSup is None) else bSup
        }
        self.redTeam = {
            "Top" : champDict[-1] if(rTop is None) else rTop,
            "Jungle" : champDict[-1] if(rJg is None) else rJg,
            "Mid" : champDict[-1] if(rMid is None) else rMid,
            "Bot" : champDict[-1] if(rBot is None) else rBot,
            "Sup" : champDict[-1] if(rSup is None) else rSup
        }
        self.blueTeamPlayers = {
            "Top" : None,
            "Jungle" : None,
            "Mid" : None,
            "Bot" : None,
            "Sup" : None
        } 
        self.redTeamPlayers = {
            "Top" : None,
            "Jungle" : None,
            "Mid" : None,
            "Bot" : None,
            "Sup" : None
        }

        self.unavailable = set()
        self.allyChampPool = allyChampPool
        self.allySide = allySide
        self.bannedChamps = list()
        self.redPickedChamps = list()
        self.bluePickedChamps = list()
        self.step = 0

    def clone(self):
        draftStateClone = DraftState(
            self.champDict,
            self.allyChampPool,
            self.nameToChampEntry,
            self.allySide,
            self.blueTeam["Top"],
            self.blueTeam["Jungle"],
            self.blueTeam["Mid"],
            self.blueTeam["Bot"],
            self.blueTeam["Sup"],
            self.redTeam["Top"],
            self.redTeam["Jungle"],
            self.redTeam["Mid"],
            self.redTeam["Bot"],
            self.redTeam["Sup"]
        )
        draftStateClone.blueTeamPlayers = self.blueTeamPlayers.copy()
        draftStateClone.redTeamPlayers = self.redTeamPlayers.copy()
        draftStateClone.unavailable = self.unavailable.copy()
        draftStateClone.allySide = self.allySide
        draftStateClone.bannedChamps = self.bannedChamps.copy()
        draftStateClone.redPickedChamps = self.redPickedChamps.copy()
        draftStateClone.bluePickedChamps = self.bluePickedChamps.copy()
        draftStateClone.step = self.step
        
        return draftStateClone

    def toTensor(self):
        roles = ["Top", "Jungle", "Mid", "Bot", "Sup"]
        blue = list()
        red = list()
        for role in roles:
            blue.append(self.blueTeam[role].embeddingId)
            red.append(self.redTeam[role].embeddingId)

        blueTensor = torch.tensor(blue, dtype=torch.long)
        redTensor = torch.tensor(red, dtype=torch.long)
        return (blueTensor, redTensor)

    def advanceState(self, champApiId, role : str = None):
        step = self.step
        side, action = DRAFT_ORDER[step]
        if(action == "BAN"):
            self.bannedChamps.append(self.champDict[champApiId])
        elif(action == "PICK" and side == BLUE):
            if champApiId not in self.unavailable:
                self.bluePickedChamps.append(self.champDict[champApiId])
                if(role is not None):
                    self.blueTeam[role] = self.champDict[champApiId]
            else:
                print("Blue tried to pick champ that was banned or picked")
        elif(action == "PICK" and side == RED):
            if champApiId not in self.unavailable:
                self.redPickedChamps.append(self.champDict[champApiId])
                if(role is not None):
                    self.redTeam[role] = self.champDict[champApiId]
            else:
                print("Red tried to pick champ that was banned or picked")

        self.unavailable.add(champApiId)
        self.step += 1

    def assignAlliesRoles(self):
        selectedChamps = self.blueTeam if(self.allySide == BLUE) else self.redTeam
        maxSumRoleScore = -1
        roles = ["Top", "Jungle", "Mid", "Bot", "Sup"]
        bestComp = {r: None for r in roles}
        for rolePerm in itertools.permutations(roles):
            sumRoleScore = 0
            testComp = {r: None for r in roles}
            isValidRoles = True
            for player, role in zip(self.allyChampPool, rolePerm):
                if(role not in player["roleOrder"]):
                    isValidRoles = False
                    break

                roleScoreIndex = player["roleOrder"].index(role)
                sumRoleScore += player["roleScore"][roleScoreIndex]
                if(selectedChamps[role] != self.champDict[-1]):
                    if(selectedChamps[role].name not in player[role]):
                        isValidRoles = False
                        break

                    testComp[role] = player["Name"]

            if(sumRoleScore > maxSumRoleScore and isValidRoles):
                bestComp = testComp
                maxSumRoleScore = sumRoleScore

        if(self.allySide == BLUE):
            self.blueTeamPlayers = bestComp
        else:
            self.redTeamPlayers = bestComp

        return maxSumRoleScore

    def availableAllyPicks(self):
        availablePicks = set()
        assignedPicks = self.blueTeamPlayers if(self.allySide == BLUE) else self.redTeamPlayers 
        for player in self.allyChampPool:
            if(player["Name"] in assignedPicks.values()):
                continue
            for role in player["roleOrder"]:
                if(assignedPicks[role] is not None):
                    continue
                for champ in player[role]:
                    if(self.nameToChampEntry[champ].apiId not in self.unavailable):
                        draftClone = self.clone()
                        champApiId = draftClone.nameToChampEntry[champ].apiId
                        draftClone.advanceState(champApiId, role)
                        ret = self.assignAlliesRoles()
                        if(ret != -1):
                            availablePicks.add((role, champ))

        return list(availablePicks)

    def assignEnemyRoles(self, scoutReport, globalPickRate):
        rolesMappingList = mapToRoles(scoutReport)
        # roleEntry is a tuple (puuid, name, role)
        rolesMappingDict = {roleEntry[2]: roleEntry[0] for roleEntry in rolesMappingList}
        selectedChamps = self.bluePickedChamps.copy() if(self.allySide == RED) else self.redPickedChamps.copy()
        while(len(selectedChamps) < 5):
            selectedChamps.append(self.champDict[-1])
        maxSumRoleScore = float("-inf")
        roles = ["Top", "Jungle", "Mid", "Bot", "Sup"]
        bestComp = {r: self.champDict[-1] for r in roles}
        for champPerm in itertools.permutations(selectedChamps):
            sumRoleScore = 0
            testComp = {r: self.champDict[-1] for r in roles}
            for i, champ in enumerate(champPerm):
                role = roles[i]
                playerPuuid = rolesMappingDict[role]
                if(champ == self.champDict[-1]):
                    continue
                testComp[role] = champ
                prob = globalPickRate[role][champ.apiId] * 0.7 + scoutReport[playerPuuid].finalPickDistribution[role][champ.apiId] * 0.3
                sumRoleScore += math.log(prob + 1e-6)

            if(maxSumRoleScore < sumRoleScore):
                maxSumRoleScore = sumRoleScore
                bestComp = testComp

        if(self.allySide == RED):
            self.blueTeam = bestComp
        else:
            self.redTeam = bestComp




if __name__ == "__main__":
    allyChampFileName = "championPool.json"
    champDict = createChampionIds()
    nameToChampEntry = {v.name: v for v in champDict.values()}
    with open(allyChampFileName, "r", encoding="utf-8") as f:
        allyChampPool = json.load(f)

    draftState = DraftState(champDict, allyChampPool)
    draftState.blueTeam["Mid"] = nameToChampEntry["Syndra"]
    draftState.assignAlliesRoles()
    #print(draftState.availableAllyPicks())
    draftState.redPickedChamps.append(nameToChampEntry["Jinx"])
    draftState.redPickedChamps.append(nameToChampEntry["Viego"])
    draftState.redPickedChamps.append(nameToChampEntry["Garen"])
    scoutReport = loadScoutReport("scoutReport.json")
    globalPickRate = loadGlobalPickRate("matches.parquet")
    draftState.assignEnemyRoles(scoutReport, globalPickRate)
    print(draftState.redTeam)
    for role in draftState.redTeam:
        print(f"{role} : {draftState.redTeam[role].name}")
    print(draftState.toTensor())
    draftStateClone = draftState.clone()
