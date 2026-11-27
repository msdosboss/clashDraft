import requests

class ChampionEntry:
    def __init__(self, name: str, apiId: int, embeddingId: int = -1):
        self.name = name
        self.apiId = apiId
        self.embeddingId = embeddingId

    def __str__(self):
        printStr = f"name = {self.name}\n" + f"apiId = {self.apiId}\n" + f"embeddingId = {self.embeddingId}\n"

        return printStr

def loadKey(fileName):
    with open(fileName, "r") as f:
        return f.read()

def downLoadDragon(url):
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
                file.write(chunk)

def createChapionIDs():
    championjson = requests.get("https://ddragon.leagueoflegends.com/cdn/16.23.1/data/en_US/champion.json").json()
    #print(championjson["data"])
    champDict = dict()
    champList = list()
    for champion in championjson["data"]:
        print(championjson["data"][champion]["id"])
        champEntry = ChampionEntry(
            name = championjson["data"][champion]["id"],
            apiId = int(championjson["data"][champion]["key"])
        )
        champList.append(champEntry)

    champList.sort(key=lambda champ: champ.apiId)

    for i, champ in enumerate(champList):
        champ.embeddingId = i
        champDict[i] = champ

    champDict[len(champDict)] = ChampionEntry(
        name = "[EMPTY]",
        apiId = -1,
        embeddingId = len(champDict)
    )

    return champDict


if __name__ == "__main__":
    print(loadKey("apiKey.txt"))
    champDict = createChapionIDs()
    for champ in champDict.values():
        print(champ)

