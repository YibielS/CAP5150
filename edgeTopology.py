from ns import ns
from nodes import SensorNode, EdgeGateway, CloudServer

def buildEdge(gatewayCount=2, sensorsPerGateway = 3, tracePrefix="edgeBaseline"):

    cloudContainer = ns.NodeContainer()
    cloudContainer.Create(1)

    gatewayContainer = ns.NodeContainer()
    gatewayContainer.Create(gatewayCount)
# Maps NS-3 nodes to security objects
    cloudObject = CloudServer(nodeID = 0, nsNode = cloudContainer.Get(0))
    gatewayObjects = []
    sensorObjects = []
    sensorContainers = []

    nextNodeID = 1
# TCP/IP stack for all nodes
    internetStack = ns.InternetStackHelper()
    internetStack.Install(cloudContainer)
    internetStack.Install(gatewayContainer)

    lanHelper = ns.CsmaHelper()
    lanHelper.SetChannelAttribute("DataRate", ns.StringValue("10Mbps"))
    lanHelper.SetChannelAttribute("Delay", ns.TimeValue(ns.MilliSeconds(2)))
    lanHelper.SetQueue("ns3::DropTailQueue", "MaxSize", ns.StringValue("20p"))

    wanHelper = ns.PointToPointHelper()
    wanHelper.SetDeviceAttribute("DataRate", ns.StringValue("10Mbps"))
    wanHelper.SetChannelAttribute("Delay", ns.StringValue("50ms"))

    ipHelper = ns.Ipv4AddressHelper()
    cloudUplinkIps = []
    gatewayLanIps = []
# Builds out each edge subnet and WAN uplink
    for gwIdx in range(gatewayCount):
        gatewayObjects.append(EdgeGateway(nodeID = nextNodeID, nsNode = gatewayContainer.Get(gwIdx)))
        nextNodeID += 1

        wanNodes = ns.NodeContainer()
        wanNodes.Add(cloudContainer.Get(0))
        wanNodes.Add(gatewayContainer.Get(gwIdx))
        wanDevices = wanHelper.Install(wanNodes)

        ipHelper.SetBase(ns.Ipv4Address(f"10.0.{gwIdx + 1}.0"), ns.Ipv4Mask("255.255.255.0"),)
        wanInterfaces = ipHelper.Assign(wanDevices)
        cloudUplinkIps.append(wanInterfaces.GetAddress(0))

        localSensors = ns.NodeContainer()
        localSensors.Create(sensorsPerGateway)
        internetStack.Install(localSensors)
        sensorContainers.append(localSensors)


        for sensorIdx in range(sensorsPerGateway):
            sensorObj = SensorNode(nodeID = nextNodeID, nsNode = localSensors.Get(sensorIdx))
            sensorObjects.append(sensorObj)
            gatewayObjects[gwIdx].registerDownstreamSensor(sensorObj)
            nextNodeID += 1

        lanNodes = ns.NodeContainer()
        lanNodes.Add(gatewayContainer.Get(gwIdx))
        lanNodes.Add(localSensors)
        lanDevices = lanHelper.Install(lanNodes)


        ipHelper.SetBase(ns.Ipv4Address(f"192.168.{gwIdx + 1}.0"),ns.Ipv4Mask("255.255.255.0"))
        lanInterfaces = ipHelper.Assign(lanDevices)
        gatewayLanIps.append(lanInterfaces.GetAddress(0))
#Routing table and baseline traffic for aggregation
    ns.Ipv4GlobalRoutingHelper.PopulateRoutingTables()
    cloudPort = 10
    cloudServerApp = ns.UdpEchoServerHelper(cloudPort).Install(
        cloudContainer.Get(0)
    )
    cloudServerApp.Start(ns.Seconds(1.0))
    cloudServerApp.Stop(ns.Seconds(15.0))
    cloudObject.registerApp(cloudServerApp)

    edgePort = 9
    for gwIdx in range(gatewayCount):
        gatewayServerApp = ns.UdpEchoServerHelper(edgePort).Install(gatewayContainer.Get(gwIdx))
        gatewayServerApp.Start(ns.Seconds(1.0))
        gatewayServerApp.Stop(ns.Seconds(15.0))
        gatewayObjects[gwIdx].registerApp(gatewayServerApp)

        summaryClient = ns.UdpEchoClientHelper(cloudUplinkIps[gwIdx].ConvertTo(), cloudPort)
        summaryClient.SetAttribute("MaxPackets", ns.UintegerValue(5))
        summaryClient.SetAttribute("Interval", ns.TimeValue(ns.Seconds(2.0)))
        summaryClient.SetAttribute("PacketSize", ns.UintegerValue(256))
        gatewayClientApp = summaryClient.Install(gatewayContainer.Get(gwIdx))
        gatewayClientApp.Start(ns.Seconds(3.0))
        gatewayClientApp.Stop(ns.Seconds(14.0))
        gatewayObjects[gwIdx].registerApp(gatewayClientApp)

        localSensors = sensorContainers[gwIdx]
        for sensorIdx in range (sensorsPerGateway):
            sensorClient = ns.UdpEchoClientHelper(gatewayLanIps[gwIdx].ConvertTo(), edgePort)
            sensorClient.SetAttribute("MaxPackets", ns.UintegerValue(600))
            sensorClient.SetAttribute("Interval", ns.TimeValue(ns.MilliSeconds(20)))
            sensorClient.SetAttribute("PacketSize", ns.UintegerValue(512))
            sensorApp = sensorClient.Install(localSensors.Get(sensorIdx))
            sensorApp.Start(ns.Seconds(2.0))
            sensorApp.Stop(ns.Seconds(14.0))
            gatewayObjects[gwIdx].downstreamSensors[sensorIdx].registerApp(sensorApp)

    wanHelper.EnablePcapAll(f"{tracePrefix}WanTrace")
    lanHelper.EnablePcapAll(f"{tracePrefix}LanTrace")

    return {
        "cloudObject": cloudObject,
        "gatewayObjects": gatewayObjects,
        "sensorObjects": sensorObjects,
        "dosTargetIp": gatewayLanIps[0],
        "dosTargetPort": edgePort,}
def runEdgeSimulation():
    buildEdge(gatewayCount=2, sensorsPerGateway= 3)
    ns.Simulator.Stop(ns.Seconds(16.0))
    ns.Simulator.Run()
    ns.Simulator.Destroy()

if __name__ == "__main__":
    runEdgeSimulation()