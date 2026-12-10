import requests
import time
import random
import polars
import os
from collections import deque

RANKEDQUEUEID = 420
CLASHQUEUEID = 700

class ChampionEntry:
    def __init__(self, name: str, apiId: int, embeddingId: int = -1):
        self.name = name
        self.apiId = apiId
        self.embeddingId = embeddingId

    def __str__(self):
        printStr = f"name = {self.name}\n" + f"apiId = {self.apiId}\n" + f"embeddingId = {self.embeddingId}\n"

        return printStr


class MatchEntry:
    def __init__(self, matchId, rTopId = -1, bTopId = -1, rJgId = -1, bJgId = -1, rMidId = -1, bMidId = -1, rBotId = -1, bBotId = -1, rSupId = -1, bSupId = -1, bWin =-1, patch = 0):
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
        self.patch = patch


class ApiHandler:
    def __init__(self, apiKey: str):
        self.session = requests.Session()
        self.session.headers.update({"X-Riot-Token": apiKey})

    def getWithBackoff(self, url: str, maxRetries: int = 15, baseDelay: float = 1.0, maxDelay: float = 32.0):
        for attempt in range(maxRetries + 1):
            response = self.session.get(url)

            if(response.status_code == 401):
                print("apiKey has expired")
                return None

            if(response.status_code != 429):
                return response

            if(attempt == maxRetries):
                response.raise_for_status()

            sleepTime = 0

            if(response.headers.get("Retry-After") is not None):
                sleepTime = int(response.headers["Retry-After"]) + 1
                
            else:
                expBackoff = min(maxDelay, baseDelay * (2**attempt))
                sleepTime = random.uniform(0, expBackoff)

            print("API Sleep")
            time.sleep(sleepTime)
            print("API Awake")

    def getMatchFromMatchId(self, matchId: str):
        url = f"https://americas.api.riotgames.com/lol/match/v5/matches/{matchId}"
        return self.getWithBackoff(url).json()

    def getMatchHistoryFromPuuid(self, puuid: str, start: int = 0, count: int = 50, queueId: int = RANKEDQUEUEID):
        url = f"https://americas.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?queue={queueId}&start={start}&count={count}"
        return self.getWithBackoff(url).json()

    def getPuuidFromTag(self, name: str, tag:  int):
        url = f"https://americas.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{name}/{tag}"
        responseJson = self.getWithBackoff(url).json()
        return responseJson["puuid"]

    def getRankFromPuuid(self, puuid: str):
        romanToInt = {
            "I": 1,
            "II" : 2,
            "III": 3,
            "IV" : 4
        }
        url = f"https://na1.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}"
        # Prefer Solo/Duo, fallback to Flex, then unranked default
        for targetQueue in ("RANKED_SOLO_5x5", "RANKED_FLEX_SR"):
            for entry in entries:
                if entry.get("queueType") == targetQueue:
                    return entry["tier"], romanToInt[entry["rank"]]

        return "SILVER", 2  # Default baseline if player has no ranked placements

    #returns list[(apiId, score)]
    def getChampMasteryFromPuuid(self, puuid: str, count: int) -> list[(int, int)]:
        url = f"https://na1.api.riotgames.com/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}/top?count={count}"
        responseJson = self.getWithBackoff(url).json()
        masteryList = list()
        for entry in responseJson:
            masteryList.append((entry["championId"], entry["championPoints"]))
        return masteryList



def writeMatchesToDB(filePath: str, matches: list[MatchEntry]):
    if not matches:
        return

    newDf = polars.DataFrame([vars(m) for m in matches])
    if os.path.exists(filePath):
        existingDf = polars.read_parquet(filePath)
        updatedDf = polars.concat([existingDf, newDf]).unique(subset=["matchId"])
        print(f"Writing {len(matches)} entries to a database of size {len(updatedDf)}")
        updatedDf.write_parquet(filePath)
    else:
        newDf.unique(subset=["matchId"]).write_parquet(filePath)

def getExistingIds(filePath: str):
    matchIds = set()
    df = polars.read_parquet(filePath)
    for matchid in df["matchId"]:
        matchIds.add(matchid)

    return matchIds

def extractMatchEntryFromJson(matchJson):
    BLUETEAMID = 100
    REDTEAMID = 200
    if(int(matchJson["info"]["queueId"]) != RANKEDQUEUEID):
        return

    matchEntry = MatchEntry(matchJson["metadata"]["matchId"])
    champDict = createChampionIds()

    #iterate through each of the players
    for player in matchJson["info"]["participants"]:
        if(player["teamId"] == BLUETEAMID):
            if(player["teamPosition"] == "TOP"):
                matchEntry.bTopId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "JUNGLE"):
                matchEntry.bJgId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "MIDDLE"):
                matchEntry.bMidId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "BOTTOM"):
                matchEntry.bBotId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "UTILITY"):
                matchEntry.bSupId = champDict[int(player["championId"])].embeddingId

        else:
            if(player["teamPosition"] == "TOP"):
                matchEntry.rTopId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "JUNGLE"):
                matchEntry.rJgId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "MIDDLE"):
                matchEntry.rMidId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "BOTTOM"):
                matchEntry.rBotId = champDict[int(player["championId"])].embeddingId
            elif(player["teamPosition"] == "UTILITY"):
                matchEntry.rSupId = champDict[int(player["championId"])].embeddingId


    if(matchJson["info"]["participants"][0]["teamId"] == BLUETEAMID):
        matchEntry.bWin = bool(matchJson["info"]["participants"][0]["win"])
    else:
        matchEntry.bWin = not bool(matchJson["info"]["participants"][0]["win"])

    versionIndex = matchJson["info"]["gameVersion"].find(".")
    versionIndex = matchJson["info"]["gameVersion"].find(".", versionIndex + 1)
    matchEntry.patch = matchJson["info"]["gameVersion"][:versionIndex]

    return matchEntry

def addMatchesToQueue(apiHandler, matchJson, matchQueue):
    for participant in matchJson["metadata"]["participants"]:
        matchHistory = apiHandler.getMatchHistoryFromPuuid(participant)
        for match in matchHistory:
            matchQueue.append(match)


def crawlMatches(apiHandler: ApiHandler, startingSeedPuuid: str, maxMatches: int = 10000, filePath: str = "matches.parquet"):
    matchQueue = deque()
    matchIds = getExistingIds(filePath)
    matches = list()
    seedMatchHistory = apiHandler.getMatchHistoryFromPuuid(startingSeedPuuid)
    
    for match in seedMatchHistory:
        matchQueue.append(match)
    
    totalMatches = 0
    while(len(matchQueue) != 0 and totalMatches <= maxMatches):
        match = matchQueue.popleft()
        if(match in matchIds):
            continue
        matchJson = apiHandler.getMatchFromMatchId(match) 
        matchEntry = extractMatchEntryFromJson(matchJson)
        if(matchJson["info"]["queueId"] != 420):
            continue
        if(matchJson["info"]["gameDuration"] < 300):
            continue
        if(matchEntry.patch != "16.23"):
            continue
        matchIds.add(matchJson["metadata"]["matchId"])
        if(len(matchQueue) < maxMatches - totalMatches):
            addMatchesToQueue(apiHandler, matchJson, matchQueue)
        matches.append(matchEntry)

        if(totalMatches % 100 == 0):
            writeMatchesToDB(filePath, matches)
            matches = list()

        totalMatches += 1

    writeMatchesToDB("matches.parquet", matches)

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

def createChampionIds():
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

    champDict[-1] = ChampionEntry(
        name = "[EMPTY]",
        apiId = -1,
        embeddingId = len(champDict)
    )

    return champDict


if __name__ == "__main__":
    apiKey = loadKey("apiKey.txt")
    print(apiKey)
    champDict = createChampionIds()
    apiHandler = ApiHandler(apiKey)
    puuid = apiHandler.getPuuidFromTag("DevilPikachu", "donkl")
    crawlMatches(apiHandler, puuid, 33000)
