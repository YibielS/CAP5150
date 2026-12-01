from ns import ns

#Custom C++ bridge to fix issue with instantiating NS C++ variables in Python 3, Created by Gemini
ns.cppyy.cppdef("""
#include <functional>
#include "ns3/simulator.h"
#include "ns3/event-impl.h"

class PyEventImpl : public ns3::EventImpl {
    std::function<void()> m_cb;
public:
    PyEventImpl(std::function<void()> cb) : m_cb(cb) {}
protected:
    void Notify() override { m_cb(); }
};

void schedulePyEvent(double delaySec, std::function<void()> cb) {
    ns3::Simulator::Schedule(ns3::Seconds(delaySec), ns3::Create<PyEventImpl>(cb));
}
""")

scheduledCallbacks = []


def scheduleEvent(delaySec, func, *args):
    callback = lambda: func(*args)
    scheduledCallbacks.append(callback)
    ns.cppyy.gbl.schedulePyEvent(float(delaySec), callback)


def runCredentialAccess(topologyType, topologyData, telemetryLogger, startSec=4.0):
    sensorObjects = topologyData["sensorObjects"]
    gatewayObjects = topologyData["gatewayObjects"]
    cloudObject = topologyData["cloudObject"]
    attackerNode = sensorObjects[0]

    if topologyType == "cloud":
        targetNodes = [cloudObject] + sensorObjects[1:]
        payloads = ["defaultPass", "admin123", "credTier1", "credTier5"]
    elif topologyType == "edge":
        localGw = gatewayObjects[0]
        targetNodes = [localGw] + localGw.downstreamSensors[1:]
        payloads = ["defaultPass", "admin123", "credTier1", "credTier3"]
    else:
        localGw = gatewayObjects[0]
        targetNodes = [localGw] + localGw.downstreamSensors[1:]
        payloads = ["defaultPass", "admin123", "credTier1", "wrongKey"]

    def attemptAuth(target, payload):
        nowSec = ns.Simulator.Now().GetSeconds()
        isValid = target.processAuthentication(payload)
        telemetryLogger.logEvent(
            timestamp=nowSec,
            nodeID=target.nodeID,
            deviceType=target.deviceType,
            eventType="AUTH_SUCCESS" if isValid else "AUTH_FAILED",
            attackVector="CREDENTIAL_ACCESS",
            sourceID=attackerNode.nodeID,
            details=f"payload={payload}",
        )
        if isValid:
            target.compromiseNode("CREDENTIAL_ACCESS", attackerNode.nodeID, telemetryLogger)

    offset = 0.0
    for target in targetNodes:
        for payload in payloads:
            scheduleEvent(startSec + offset, attemptAuth, target, payload)
            offset += 0.25

    isolateSec = startSec + offset + 0.5
    recoveryDelay = 2.5 if topologyType == "cloud" else 1.5 if topologyType == "edge" else 0.75
    scheduleEvent(isolateSec, attackerNode.isolateDevice, telemetryLogger)
    scheduleEvent(isolateSec + recoveryDelay, attackerNode.restoreService, telemetryLogger)


def runLateralMovement(topologyType, topologyData, telemetryLogger, startSec=5.0):
    sensorObjects = topologyData["sensorObjects"]
    gatewayObjects = topologyData["gatewayObjects"]
    cloudObject = topologyData["cloudObject"]
    entrySensor = sensorObjects[0]

    scheduleEvent(startSec, entrySensor.compromiseNode, "LATERAL_MOVEMENT", entrySensor.nodeID, telemetryLogger)

    if topologyType == "cloud":
        scheduleEvent(startSec + 1.0, entrySensor.injectPayload, cloudObject, telemetryLogger, False)
        for idx, peer in enumerate(sensorObjects[1:]):
            scheduleEvent(startSec + 2.0 + (idx * 0.5), peer.compromiseNode, "LATERAL_MOVEMENT", cloudObject.nodeID, telemetryLogger)
        scheduleEvent(startSec + 5.5, cloudObject.isolateDevice, telemetryLogger)
        scheduleEvent(startSec + 8.5, cloudObject.restoreService, telemetryLogger)

    elif topologyType == "edge":
        localGw = gatewayObjects[0]
        scheduleEvent(startSec + 1.0, entrySensor.injectPayload, localGw, telemetryLogger, False)
        for idx, peer in enumerate(localGw.downstreamSensors[1:]):
            scheduleEvent(startSec + 2.0 + (idx * 0.5), localGw.lateralAttack, peer, telemetryLogger, False)
        scheduleEvent(startSec + 3.5, localGw.severDownstream, telemetryLogger)
        scheduleEvent(startSec + 4.0, localGw.lateralAttack, cloudObject, telemetryLogger, True)
        scheduleEvent(startSec + 5.5, localGw.restoreService, telemetryLogger)

    elif topologyType == "fine":
        scheduleEvent(startSec + 1.0, entrySensor.injectPayload, sensorObjects[1], telemetryLogger, False)
        scheduleEvent(startSec + 1.5, entrySensor.injectPayload, sensorObjects[2], telemetryLogger, True)
        scheduleEvent(startSec + 2.0, entrySensor.injectPayload, cloudObject, telemetryLogger, True)
        scheduleEvent(startSec + 2.5, entrySensor.isolateDevice, telemetryLogger)
        scheduleEvent(startSec + 3.5, entrySensor.restoreService, telemetryLogger)


def runNetworkDos(topologyType, topologyData, telemetryLogger, startSec=5.0, stopSec=11.0):
    sensorObjects = topologyData["sensorObjects"]
    targetIp = topologyData["dosTargetIp"]
    targetPort = topologyData["dosTargetPort"]

    if topologyType == "cloud":
        floodingSensors = sensorObjects[:3]
        recoveryDelay = 3.0
    elif topologyType == "edge":
        floodingSensors = sensorObjects[:2]
        recoveryDelay = 1.75
    else:
        floodingSensors = sensorObjects[:1]
        recoveryDelay = 1.0

    for sensor in floodingSensors:
        scheduleEvent(startSec, sensor.compromiseNode, "NETWORK_DOS", sensor.nodeID, telemetryLogger)
        sensor.floodUpstream(targetIp, targetPort, startSec, stopSec)
        scheduleEvent(stopSec, sensor.isolateDevice, telemetryLogger)
        scheduleEvent(stopSec + recoveryDelay, sensor.restoreService, telemetryLogger)