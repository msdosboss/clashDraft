from api import createChampionIds
import polars
from api import ApiHandler
from api import loadKey
from api import RANKEDQUEUEID
from api import CLASHQUEUEID

tierDict = {
    "IRON" : 0,
    "BRONZE": 10,
    "SILVER": 20,
    "GOLD": 30,
    "PLATINUM": 40,
    "EMERALD": 50,
    "DIAMOND": 60,
    "MASTER": 70,
    "GRANDMASTER": 80,
    "CHALLENGER": 90
}

def createEmptyPickRateDict():
    pickRateDict = {
        "Top": dict(),
        "Jungle": dict(),
        "Mid": dict(),
        "Bot": dict(),
        "Sup": dict()
    }
    for role in pickRateDict:
        for entry in champDict:
            if(entry == -1):
                continue
            pickRateDict[role][entry] = 0

    return pickRateDict

#Don't want to make excessive http requests, so I just do this once
champDict = createChampionIds()

class IndividualReport:
    def __init__(self, puuid: str):
        self.puuid = puuid
        self.roleCounts = {"Top": 0, "Jungle": 0, "Mid": 0, "Bot": 0, "Sup": 0}
        self.champCounts = createEmptyPickRateDict()
        self.roleProbDict = {"Top": 0.0, "Jungle": 0.0, "Mid": 0.0, "Bot": 0.0, "Sup": 0.0}
        self.pickRateDict = createEmptyPickRateDict()
        self.finalPickDistribution = createEmptyPickRateDict()
        self.masteryList = []
        self.normMasteryDict = {}
        self.totalGames = 0

    def addEntry(self, role: str, champ: int):
        self.totalGames += 1
        self.roleCounts[role] += 1
        self.champCounts[role][champ] += 1

        # Recompute all proportions cleanly from current counts
        for r in self.roleCounts:
            self.roleProbDict[r] = self.roleCounts[r] / self.totalGames
            for c in self.champCounts[r]:
                self.pickRateDict[r][c] = self.champCounts[r][c] / self.totalGames

    def updateProbDict(self):
        if(self.totalGames == 0):
            return
        numOfGamesPerRole = {
            "Top": 0,
            "Jungle" : 0,
            "Mid" : 0,
            "Bot" : 0,
            "Sup" : 0,
        }
        for role in self.pickRateDict:
            for entry in self.pickRateDict[role]:
                numOfGamesPerRole[role] += self.pickRateDict[role][entry]

        for role in self.roleProbDict:
            self.roleProbDict[role] = numOfGamesPerRole[role]

    def addMastery(masteryList: list):
        self.masteryList = masteryList
        totalMasteryScore = 0
        for entry in masteryList:
            totalMasteryScore += entry[1]
        for entry in masteryList:
            self.normMasteryDict[entry[0]] = entry[1] / totalMasteryScore

    def finalizePrior(globalPickRate):
        for role in self.finalPickDistribution:
            for champ in self.finalPickDistribution[role]:
                if(champ in self.normMasteryDict):
                    self.finalPickDistribution[role][champ] = 0.65 * pickRateDict[role][champ] + 0.25 * self.normMasteryDict[champ] + 0.1 * globalPickRate[role][champ]
                else:
                    self.finalPickDistribution = 0.65 * pickRateDict[role][champ] + 0.1 * globalPickRate[role][champ]


"""def banScore(numOfGames: int, winRate: float, tier: str, rank: int):
    #Ex/ Gold 2 = 35
    rankWeight = tierDict[tier] + ((4 - rank) * 2.5)
    winRateWeight = 10000
    winRateMod = winRate - 0.5
    banScore = ((numOfGames * pow(rankWeight, 2)) + winRateWeight * winRateMod) + numOfGames
    return banScore
"""

#Returns Dict in form of dict[ROLE][APIID] (Not embeddingID)
def globalPickRate(fileName: str):
    embeddingToApi = dict()
    for entry in champDict:
        embeddingToApi[champDict[entry].embeddingId] = entry

    df = polars.read_parquet(fileName)
    role_cols = [
        "bTopId", "bJgId", "bMidId", "bBotId", "bSupId",
        "rTopId", "rJgId", "rMidId", "rBotId", "rSupId",
    ]
    #Remove non complete entries
    df = df.filter(
        polars.all_horizontal(
            (polars.col(c) >= 0) & (polars.col(c) <= champDict[-1].embeddingId) for c in role_cols
        )
    )

    pickRateDict = createEmptyPickRateDict()

    for rTopPick, bTopPick in zip(df["rTopId"], df["bTopId"]):
        pickRateDict["Top"][embeddingToApi[rTopPick]] += 1
        pickRateDict["Top"][embeddingToApi[bTopPick]] += 1

    for rJgPick, bJgPick in zip(df["rJgId"], df["bJgId"]):
        pickRateDict["Jungle"][embeddingToApi[rJgPick]] += 1
        pickRateDict["Jungle"][embeddingToApi[bJgPick]] += 1

    for rMidPick, bMidPick in zip(df["rMidId"], df["bMidId"]):
        pickRateDict["Mid"][embeddingToApi[rMidPick]] += 1
        pickRateDict["Mid"][embeddingToApi[bMidPick]] += 1

    for rBotPick, bBotPick in zip(df["rBotId"], df["bBotId"]):
        pickRateDict["Bot"][embeddingToApi[rBotPick]] += 1
        pickRateDict["Bot"][embeddingToApi[bBotPick]] += 1

    for rSupPick, bSupPick in zip(df["rSupId"], df["bSupId"]):
        pickRateDict["Sup"][embeddingToApi[rSupPick]] += 1
        pickRateDict["Sup"][embeddingToApi[bSupPick]] += 1


    for role in pickRateDict:
        for entry in pickRateDict[role]:
            pickRateDict[role][entry] = pickRateDict[role][entry] / (len(df) * 2)

    return pickRateDict

def findPlayerIndex(matchJson, puuid):
    for i in range(10):
        if(matchJson["metadata"]["participants"][i] == puuid):
            return i

    return -1

def buildEnemyScoutReport(apiHandler, enemyPuuids, globalPickRate):
    scoutReport = dict()
    numOfRankedGames = 30
    numOfClashGames = 15
    startGame = 0
    apiToKeys = {
        "TOP" : "Top",
        "JUNGLE": "Jungle",
        "MIDDLE": "Mid",
        "BOTTOM": "Bot",
        "UTILITY" : "Sup"
    }
    for enemyPuuid in enemyPuuids:
        scoutReport[enemyPuuid] = IndividualReport(enemyPuuid)
        scoutReport[enemyPuuid].addMastery(apiHandler.getChampMasteryFromPuuid(enemyPuuid, 10))
        rankedMatchesList = apiHandler.getMatchHistoryFromPuuid(enemyPuuid, startGame, numOfRankedGames, RANKEDQUEUEID)
        clashMatchesList = apiHandler.getMatchHistoryFromPuuid(enemyPuuid, startGame, numOfClashGames, CLASHQUEUEID)

        for match in set(rankedMatchesList + clashMatchesList):
            matchJson = apiHandler.getMatchFromMatchId(match)
            playerIndex = findPlayerIndex(matchJson, enemyPuuid)
            #Roles don't get assigned on remake
            pos = matchJson["info"]["participants"][playerIndex].get("teamPosition")
            if pos not in apiToKeys:
                continue
            role = apiToKeys[pos]
            champApiId = matchJson["info"]["participants"][playerIndex]["championId"]
            scoutReport[enemyPuuid].addEntry(role, champApiId)

        scoutReport[enemyPuuid].finalizePrior(globalPickRate)

    return scoutReport

def tagToPuuids(apiHandler, nameList, tagList):
    puuids = list()
    for name, tag in zip(nameList, tagList):
        puuids.append(apiHandler.getPuuidFromTag(name, tag))

    return puuids

if __name__ == "__main__":
    apiKey = loadKey("apiKey.txt")
    apiHandler = ApiHandler(apiKey)
    nameList = [
        "Natech97",
        "Lta Bomber",
        "orcaworshiper54",
        "DrChopter",
        "UGman4404"
    ]
    tagList = [
        "NA1",
        "NA1",
        "1116",
        "NA1",
        "NA1"
    ]
    puuidsList = tagToPuuids(apiHandler, nameList, tagList)
    pickRateDict = globalPickRate("matches.parquet")
    scoutReport = buildEnemyScoutReport(apiHandler, puuidsList, pickRateDict)
    print(scoutReport[puuidsList[0]].roleProbDict)
