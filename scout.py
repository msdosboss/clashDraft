from api import createChampionIds
import polars
from api import ApiHandler
from api import loadKey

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

champDict = createChampionIds()

def banScore(numOfGames: int, winRate: float, tier: str, rank: int):
    #Ex/ Gold 2 = 35
    rankWeight = tierDict[tier] + ((4 - rank) * 2.5)
    winRateWeight = 10000
    winRateMod = winRate - 0.5
    banScore = ((numOfGames * pow(rankWeight, 2)) + winRateWeight * winRateMod) + numOfGames
    return banScore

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

def buildEnemyScoutReport(apiHandler, enemyPuuids, globalPickRate):
    champsMastery = list()
    for puuid in enemyPuuids:
        champsMastery.append(apiHandler.getChampMasteryFromPuuid(puuid, 10))

    print(champsMastery)
    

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
    buildEnemyScoutReport(apiHandler, puuidsList, pickRateDict)
