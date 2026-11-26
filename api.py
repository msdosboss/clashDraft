import requests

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
    for champion in championjson["data"]:
        print(championjson["data"][champion]["id"])

if __name__ == "__main__":
    print(loadKey("apiKey.txt"))
    createChapionIDs()

