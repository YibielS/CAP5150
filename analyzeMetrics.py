import csv
import os

TOTAL_NODES = {
    "cloud": 7,
    "edge": 9,
    "fine": 10,
}

TOPOLOGIES = ["cloud", "edge", "fine"]
SCENARIOS = ["credentialAccess", "lateralMovement", "networkDos"]


def analyzeCsv(topology, scenario, resultsDir="results"):
    filePath = os.path.join(resultsDir, f"{topology}_{scenario}_events.csv")
    with open(filePath, mode="r", encoding="utf-8") as csvFile:
        rows = list(csv.DictReader(csvFile))

    compromisedNodes = set()
    compromiseTimes = []
    restoreTimes = []
    authSuccess = 0
    authFailed = 0
    lateralBlocked = 0
    cloudCompromiseTime = None
    firstEventTime = float(rows[0]["timestamp"]) if rows else 0.0

    for row in rows:
        ts = float(row["timestamp"])
        eventType = row["eventType"]
        nodeID = int(row["nodeID"])

        if eventType == "NODE_COMPROMISED":
            compromisedNodes.add(nodeID)
            compromiseTimes.append(ts)
            if nodeID == 0 and cloudCompromiseTime is None:
                cloudCompromiseTime = ts
        elif eventType == "SERVICE_RESTORED":
            restoreTimes.append(ts)
        elif eventType == "AUTH_SUCCESS":
            authSuccess += 1
        elif eventType == "AUTH_FAILED":
            authFailed += 1
        elif eventType == "LATERAL_BLOCKED":
            lateralBlocked += 1

    pctCompromised = round((len(compromisedNodes) / TOTAL_NODES[topology]) * 100.0, 2)

    if cloudCompromiseTime is not None:
        timeToObjective = round(cloudCompromiseTime - firstEventTime, 2)
    else:
        timeToObjective = "Contained"

    totalAuth = authSuccess + authFailed
    authSuccessRate = round((authSuccess / totalAuth) * 100.0, 2) if totalAuth > 0 else "N/A"

    if compromiseTimes and restoreTimes:
        mttr = round(max(restoreTimes) - min(compromiseTimes), 2)
    elif restoreTimes:
        mttr = round(max(restoreTimes) - firstEventTime, 2)
    else:
        mttr = "N/A"

    return {
        "topology": topology,
        "scenario": scenario,
        "compromisedCount": len(compromisedNodes),
        "totalNodes": TOTAL_NODES[topology],
        "pctCompromised": pctCompromised,
        "timeToObjectiveSec": timeToObjective,
        "authSuccessRatePct": authSuccessRate,
        "mttrSec": mttr,
        "lateralBlockedCount": lateralBlocked,
    }


def runAnalysis():
    summaryRows = []
    for topology in TOPOLOGIES:
        for scenario in SCENARIOS:
            summaryRows.append(analyzeCsv(topology, scenario))

    outputPath = os.path.join("results", "summaryMetrics.csv")
    fieldNames = list(summaryRows[0].keys())
    with open(outputPath, mode="w", newline="", encoding="utf-8") as csvFile:
        writer = csv.DictWriter(csvFile, fieldnames=fieldNames)
        writer.writeheader()
        writer.writerows(summaryRows)

    print(f"{'Topology':<8} {'Scenario':<18} {'Comp%':<8} {'TTO(s)':<11} {'Auth%':<8} {'MTTR(s)':<8} {'Blocked':<7}")
    print("-" * 74)
    for r in summaryRows:
        print(
            f"{r['topology']:<8} {r['scenario']:<18} {r['pctCompromised']:<8} "
            f"{str(r['timeToObjectiveSec']):<11} {str(r['authSuccessRatePct']):<8} "
            f"{str(r['mttrSec']):<8} {r['lateralBlockedCount']:<7}"
        )
    print(f"\nSaved -> {outputPath}")


if __name__ == "__main__":
    runAnalysis()