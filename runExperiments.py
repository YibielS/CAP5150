from ns import ns
from telemetry import Logger
from cloudTopology import buildCloud
from edgeTopology import buildEdge
from fineTopology import buildFine
from attackEngine import runCredentialAccess, runLateralMovement, runNetworkDos


def executeScenario(topologyName, scenarioName):
    tracePrefix = f"results/{topologyName}_{scenarioName}"
    telemetryLogger = Logger(
        outputDir="results",
        topologyName=topologyName,
        scenarioName=scenarioName,
    )

    if topologyName == "cloud":
        topologyData = buildCloud(sensorCount=6, tracePrefix=tracePrefix)
    elif topologyName == "edge":
        topologyData = buildEdge(gatewayCount=2, sensorsPerGateway=3, tracePrefix=tracePrefix)
    else:
        topologyData = buildFine(zoneCount=3, sensorsPerZone=2, tracePrefix=tracePrefix)

    if scenarioName == "credentialAccess":
        runCredentialAccess(topologyName, topologyData, telemetryLogger)
    elif scenarioName == "lateralMovement":
        runLateralMovement(topologyName, topologyData, telemetryLogger)
    elif scenarioName == "networkDos":
        runNetworkDos(topologyName, topologyData, telemetryLogger)

    ns.Simulator.Stop(ns.Seconds(16.0))
    ns.Simulator.Run()
    ns.Simulator.Destroy()
    print(f"[DONE] {topologyName} | {scenarioName}")


def runAllExperiments():
    for topologyName in ["cloud", "edge", "fine"]:
        for scenarioName in ["baseline", "credentialAccess", "lateralMovement", "networkDos"]:
            executeScenario(topologyName, scenarioName)


if __name__ == "__main__":
    runAllExperiments()