from ns import ns


class Device:
    def __init__(self, nodeID, deviceType, privilege, nsNode = None, ipAddress =""):
        self.nodeID = nodeID
        self.deviceType = deviceType
        self.privilege = privilege
        self.compromised = False
        self.isolated = False
        self.nsNode = nsNode
        self.ipAddress= ipAddress
        self.authToken = f"credTier{privilege}"
        self.activeApps = []

    def compromiseNode(self, attackType, sourceNodeID, Logger):
        if not self.compromised:
            self.compromised = True
            nowSec = ns.Simulator.Now().GetSeconds()
            Logger.logEvent(
                timestamp=nowSec,
                nodeID=self.nodeID,
                deviceType=self.deviceType,
                eventType="NODE_COMPROMISED",
                attackVector=attackType,
                sourceID=sourceNodeID,
                details=f"privilege={self.privilege}"
            )

    def isolateDevice(self, Logger):
        if not self.isolated:
            self.isolated = True
            nowSec = ns.Simulator.Now().GetSeconds()
            for appContainer in self.activeApps:
                appContainer.Stop(ns.Seconds(nowSec))
            Logger.logEvent(
                timestamp=nowSec,
                nodeID=self.nodeID,
                deviceType=self.deviceType,
                eventType="DEVICE_ISOLATED",
                attackVector="REMEDIATION",
                sourceID=self.nodeID,
                details="appsStopped",
            )

    def registerApp(self, appContainer):
        self.activeApps.append(appContainer)
    def processAuthentication(self, credential):
        return credential == self.authToken

    def restoreService(self, Logger):
        self.compromised = False
        self.isolated = False
        nowSec = ns.Simulator.Now().GetSeconds()
        for appContainer in self.activeApps:
            appContainer.Start(ns.Seconds(nowSec))

        Logger.logEvent(
            timestamp=nowSec,
            nodeID=self.nodeID,
            deviceType=self.deviceType,
            eventType="SERVICE_RESTORED",
            attackVector="RECOVERY",
            sourceID=self.nodeID,
            details="appsRestarted", 
        )

    
    
class SensorNode(Device):
    def __init__(self, nodeID, nsNode = None, ipAddress = ""):
        super().__init__(
            nodeID=nodeID,
            deviceType="Sensor",
            privilege=1,
            nsNode=nsNode,
            ipAddress=ipAddress,
            )
    def floodUpstream(self, targetIp, targetPort, startSec, stopSec):
        if self.nsNode is None:
            return None
        floodClient = ns.UdpEchoClientHelper(targetIp.ConvertTo(), targetPort)
        floodClient.SetAttribute("MaxPackets", ns.UintegerValue(200000))
        floodClient.SetAttribute("Interval", ns.TimeValue(ns.MicroSeconds(50)))
        floodClient.SetAttribute("PacketSize", ns.UintegerValue(1400))

        floodApps = floodClient.Install(self.nsNode)
        floodApps.Start(ns.Seconds(startSec))
        floodApps.Stop(ns.Seconds(stopSec))
        self.registerApp(floodApps)
        return floodApps


    def injectPayload(self, targetDevice, telemetryLogger, isBlocked=False):
        nowSec = ns.Simulator.Now().GetSeconds()
        if isBlocked or self.isolated:
            telemetryLogger.logEvent(
                timestamp=nowSec,
                nodeID=targetDevice.nodeID,
                deviceType=targetDevice.deviceType,
                eventType="LATERAL_BLOCKED",
                attackVector="LATERAL_MOVEMENT",
                sourceID=self.nodeID,
                details="payloadBlocked",
            )
            return False
        targetDevice.compromiseNode("LATERAL_MOVEMENT", self.nodeID, telemetryLogger)
        return True

class EdgeGateway(Device):
    def __init__(self, nodeID, subnetAddress="", nsNode=None, ipAddress=""):
        super().__init__(
            nodeID=nodeID,
            deviceType="EdgeGateway",
            privilege=3,
            nsNode=nsNode,
            ipAddress=ipAddress,
        )
        self.subnetAddress = subnetAddress
        self.routingTable = {}
        self.downstreamSensors = []

    def registerDownstreamSensor(self, sensorObj):
        self.downstreamSensors.append(sensorObj)

    def scanLocalSubnet(self):
        return [sensor for sensor in self.downstreamSensors if not sensor.isolated]

    def lateralAttack(self, targetDevice, telemetryLogger, isBlocked=False):
        nowSec = ns.Simulator.Now().GetSeconds()
        if isBlocked or self.isolated:
            telemetryLogger.logEvent(
                timestamp=nowSec,
                nodeID=targetDevice.nodeID,
                deviceType=targetDevice.deviceType,
                eventType="LATERAL_BLOCKED",
                attackVector="LATERAL_MOVEMENT",
                sourceID=self.nodeID,
                details="gatewayPivotBlocked",
            )
            return False
        targetDevice.compromiseNode("LATERAL_MOVEMENT", self.nodeID, telemetryLogger)
        return True

    def severDownstream(self, telemetryLogger):
        for sensor in self.downstreamSensors:
            sensor.isolateDevice(telemetryLogger)

class CloudServer(Device):
    def __init__(self, nodeID, nsNode=None, ipAddress=""):
        super().__init__(
            nodeID=nodeID,
            deviceType="CloudServer",
            privilege=5,
            nsNode=nsNode,
            ipAddress=ipAddress,
        )
        self.cloudDb = {}
        self.activeConnections = []

    def measureResources(self, expectedPackets, receivedPackets, telemetryLogger):
        nowSec = ns.Simulator.Now().GetSeconds()
        availabilityRate = (
            (receivedPackets / expectedPackets) * 100.0 if expectedPackets > 0 else 0.0
        )
        statusTag = "SERVICE_DEGRADED" if availabilityRate < 80.0 else "SERVICE_HEALTHY"
        telemetryLogger.logEvent(
            timestamp=nowSec,
            nodeID=self.nodeID,
            deviceType=self.deviceType,
            eventType=statusTag,
            attackVector="NETWORK_DOS",
            sourceID=self.nodeID,
            details=f"availability={round(availabilityRate, 2)}%",
        )
        return availabilityRate

    def initiateLockdown(self, gateways, telemetryLogger):
        for gateway in gateways:
            gateway.severDownstream(telemetryLogger)
            gateway.isolateDevice(telemetryLogger)