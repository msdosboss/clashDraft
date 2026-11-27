import requests
import time
import random
import polars
import os

class ChampionEntry:
    def __init__(self, name: str, apiId: int, embeddingId: int = -1):
        self.name = name
        self.apiId = apiId
        self.embeddingId = embeddingId

    def __str__(self):
        printStr = f"name = {self.name}\n" + f"apiId = {self.apiId}\n" + f"embeddingId = {self.embeddingId}\n"

        return printStr


class MatchEntry:
    def __init__(self, matchId, rTopId, bTopId, rJgId, bJgId, rMidId, bMidId, rBotId, bBotId, rSupId, bSupId, bWin, patchMinor):
        self.matchId = matchId
        self.rTopId = rTopId
        self.bTopId = bTopId
        self.rJgId = rJgId
        self.bJgId = bJgId
        self.rMidId = rMidId
        self.bMidId = bMidId
        self.rBotId = rBotId
        self.bBotId = bBotId
        self.rSupId = rSupId
        self.bSupId = bSupId
        self.bWin = bWin
        self.patchMinor = patchMinor


class ApiHandler:
    def __init__(self, apiKey: str):
        self.session = requests.Session()
        self.session.headers.update({"X-Riot-Token": apiKey})

    def getWithBackoff(self, url: str, maxRetries: int = 5, baseDelay: float = 1.0, maxDelay: float = 32.0):
        for attempt in range(maxRetries + 1):
            response = self.session.get(url)

            if(response.status_code != 429):
                return response

            if(attempt == maxRetries):
                self.session.raise_for_status()

            expBackoff = min(maxDelay, baseDelay * (2**attempt))
            sleepTime = random.uniform(0, expBackoff)

            time.sleep(sleepTime)

    def getMatchFromMatchId(self, matchId: str):
        url = f"https://americas.api.riotgames.com/lol/match/v5/matches/{matchId}"
        return self.getWithBackoff(url).json()

    def getMatchHistoryFromPuuid(self, puuid: str, start: int = 0, count: int = 20):
        url = f"https://americas.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start={start}&count={count}"
        return self.getWithBackoff(url).json()

    def getPuuidFromTag(self, name: str, tag: int):
        url = f"https://americas.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{name}/{tag}"
        responseJson = self.getWithBackoff(url).json()
        return responseJson["puuid"]

def writeMatchesToDB(filePath: str, matches: list[MatchEntry]):
    if not matches:
        return

    newDf = polars.DataFrame([vars(m) for m in matches])
    if os.path.exists(filePath):
        existingDf = polars.read_parquet(filePath)
        updatedDf = polars.concat([existingDf, newDf]).unique(subset=["matchId"])
        updatedDf.write_parquet(filePath)
    else:
        newDf.unique(subset=["matchId"]).write_parquet(filePath)


def loadKey(fileName: str):
    with open(fileName, "r") as f:
        return f.read().strip()

def downLoadDragon(url: str):
    with requests.get(url, stream=True) as response:
        response.raise_for_status()
        #The url should be in the form 
        #https://ddragon.leagueoflegends.com/cdn/dragontail-xx.xx.x.tgz
        fileNameIndex = url.rfind("/") + 1
        fileName = url[fileNameIndex:]
        print(fileName)
        #writing in chunks to prevent all of ram from filling up with downloaded file
        with open(fileName, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

def createChapionIDs():
    championjson = requests.get("https://ddragon.leagueoflegends.com/cdn/16.23.1/data/en_US/champion.json").json()
    #print(championjson["data"])
    champDict = dict()
    champList = list()
    for champion in championjson["data"]:
        champEntry = ChampionEntry(
            name = championjson["data"][champion]["id"],
            apiId = int(championjson["data"][champion]["key"])
        )
        champList.append(champEntry)

    champList.sort(key=lambda champ: champ.apiId)

    for i, champ in enumerate(champList):
        champ.embeddingId = i
        champDict[champ.apiId] = champ

    champDict[len(champDict)] = ChampionEntry(
        name = "[EMPTY]",
        apiId = -1,
        embeddingId = len(champDict)
    )

    return champDict


if __name__ == "__main__":
    apiKey = loadKey("apiKey.txt")
    print(apiKey)
    champDict = createChapionIDs()
    apiHandler = ApiHandler(apiKey)
    puuid = apiHandler.getPuuidFromTag("Drchopter", "NA1")
    print(puuid)
    matchList = apiHandler.getMatchHistoryFromPuuid(puuid)
    print(apiHandler.getMatchFromMatchId(matchList[0])["info"]["queueId"])
