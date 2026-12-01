import logging
import csv
import os

class Logger:
    def __init__(self, outputDir = "results", topologyName = "cloud",scenarioName="baseline"):
        self.outputDir = outputDir
        self.topologyName = topologyName
        self.scenarioName = scenarioName
        self.eventRecords = []

        os.makedirs(self.outputDir, exist_ok=True)
        self.outputPath = os.path.join(self.outputDir, f"{self.topologyName}_{self.scenarioName}_events.csv")

        self.fieldNames = [
            "timestamp",
            "topology",
            "scenario",
            "nodeID",
            "deviceType",
            "eventType",
            "attackVector",
            "sourceID",
            "details",
        ]
        self.initCsvFile()
    def initCsvFile(self):
        with open(self.outputPath, mode="w", newline="", encoding="utf-8") as csvFile:
            writer = csv.DictWriter(csvFile, fieldnames=self.fieldNames)
            writer.writeheader()
    def logEvent(self, timestamp,nodeID,deviceType,  eventType, attackVector,  sourceID, details="",):
        record = {
            "timestamp": round(float(timestamp), 4),
            "topology": self.topologyName,
            "scenario": self.scenarioName,
            "nodeID": nodeID,
            "deviceType": deviceType,
            "eventType": eventType,
            "attackVector": attackVector,
            "sourceID": sourceID,
            "details": details,
        }
        self.eventRecords.append(record)

        with open(self.outputPath, mode="a", newline="", encoding="utf-8") as csvFile:
            writer = csv.DictWriter(csvFile, fieldnames=self.fieldNames)
            writer.writerow(record)

    def getEventsByType(self, eventType):
        return [row for row in self.eventRecords if row["eventType"] == eventType]