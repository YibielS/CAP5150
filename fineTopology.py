from ns import ns
from nodes import SensorNode, EdgeGateway, CloudServer

def addStaticRoute(targetNode, destinationIp, networkMask, nextHopIp, interfaceId):
    ipv4 = targetNode.GetObject[ns.Ipv4]()
    staticHelper = ns.Ipv4StaticRoutingHelper()
    staticTable = staticHelper.GetStaticRouting(ipv4)
    staticTable.AddNetworkRouteTo(
        ns.Ipv4Address(destinationIp),
        ns.Ipv4Mask(networkMask),
        ns.Ipv4Address(nextHopIp),
        interfaceId,
    )

def buildFine(zoneCount =3, sensorsPerZone=2, tracePrefix="fineBaseline"):
    cloudContainer = ns.NodeContainer()
    cloudContainer.Create(1)

    zoneGatewayContainer = ns.NodeContainer()
    zoneGatewayContainer.Create(zoneCount)

    cloudObject = CloudServer(nodeID=0, nsNode=cloudContainer.Get(0))
    gatewayObjects = []
    sensorObjects = []
    zoneSensorContainers = []
    nextNodeID = 1
#TCP/IP Settings/stack
    staticRouting = ns.Ipv4StaticRoutingHelper()
    internetStack = ns.InternetStackHelper()
    internetStack.SetRoutingHelper(staticRouting)
    internetStack.Install(cloudContainer)
    internetStack.Install(zoneGatewayContainer)

#isolated microzones for CSMA /WAN
    zoneLanHelper = ns.CsmaHelper()
    zoneLanHelper.SetChannelAttribute("DataRate", ns.StringValue("10Mbps"))
    zoneLanHelper.SetChannelAttribute("Delay", ns.TimeValue(ns.MilliSeconds(1)))
    zoneLanHelper.SetQueue("ns3::DropTailQueue", "MaxSize", ns.StringValue("20p"))

    wanHelper = ns.PointToPointHelper()
    wanHelper.SetDeviceAttribute("DataRate", ns.StringValue("10Mbps"))
    wanHelper.SetChannelAttribute("Delay", ns.StringValue("50ms"))

    ipHelper = ns.Ipv4AddressHelper()
    zoneGatewayIps = []
    cloudUplinkIps = []

    for zIdx in range (zoneCount):
        gatewayObjects.append(EdgeGateway(nodeID=nextNodeID, nsNode=zoneGatewayContainer.Get(zIdx)))
        nextNodeID += 1

        wanNodes = ns.NodeContainer()
        wanNodes.Add(cloudContainer.Get(0))
        wanNodes.Add(zoneGatewayContainer.Get(zIdx))
        wanDevices = wanHelper.Install(wanNodes)

        wanSubnet = f"10.10.{zIdx + 1}.0"
        ipHelper.SetBase(
            ns.Ipv4Address(wanSubnet),
            ns.Ipv4Mask("255.255.255.0"),
        )
        wanIfaces = ipHelper.Assign(wanDevices)
        cloudIpStr = f"10.10.{zIdx + 1}.1"
        gwWanIpStr = f"10.10.{zIdx + 1}.2"
        cloudUplinkIps.append(wanIfaces.GetAddress(0))
#Isolated bus environment between the gateway and the zone sensors

        zoneSensors = ns.NodeContainer()
        zoneSensors.Create(sensorsPerZone)
        internetStack.Install(zoneSensors)
        zoneSensorContainers.append(zoneSensors)

        for x in range (sensorsPerZone):
            sensorObj = SensorNode(nodeID=nextNodeID, nsNode=zoneSensors.Get(x))
            sensorObjects.append(sensorObj)
            gatewayObjects[zIdx].registerDownstreamSensor(sensorObj)
            nextNodeID +=1

        busNodes = ns.NodeContainer()
        busNodes.Add(zoneGatewayContainer.Get(zIdx))
        busNodes.Add(zoneSensors)
        busDevices = zoneLanHelper.Install(busNodes)

        zoneSubnet = f"172.16.{zIdx + 1}.0"
        ipHelper.SetBase(
            ns.Ipv4Address(zoneSubnet),
            ns.Ipv4Mask("255.255.255.0"),
        )
        lanIfaces = ipHelper.Assign(busDevices)
        gwLanIpStr = f"172.16.{zIdx + 1}.1"
        zoneGatewayIps.append(lanIfaces.GetAddress(0))
#ACL rule where sensors can only reach their own gateway
        for sIdx in range(sensorsPerZone):
            addStaticRoute(
                targetNode=zoneSensors.Get(sIdx),
                destinationIp=gwLanIpStr,
                networkMask="255.255.255.255",
                nextHopIp=gwLanIpStr,
                interfaceId=1,
            )
# ACL rule where gateway can only forward to cloud
        addStaticRoute(
            targetNode=zoneGatewayContainer.Get(zIdx),
            destinationIp=cloudIpStr,
            networkMask="255.255.255.255",
            nextHopIp=cloudIpStr,
            interfaceId=1,
        )

# ACL rule where cloud can return info to each zone

        addStaticRoute(
            targetNode=cloudContainer.Get(0),
            destinationIp=gwWanIpStr,
            networkMask="255.255.255.255",
            nextHopIp=gwWanIpStr,
            interfaceId=zIdx + 1,
        )
    cloudPort = 10
    cloudApp = ns.UdpEchoServerHelper(cloudPort).Install(cloudContainer.Get(0))
    cloudApp.Start(ns.Seconds(1.0))
    cloudApp.Stop(ns.Seconds(15.0))
    cloudObject.registerApp(cloudApp)
    zonePort = 9

    for zIdx in range (zoneCount):
        gatewayServer = ns.UdpEchoServerHelper(zonePort).Install(
            zoneGatewayContainer.Get(zIdx)
        )
        gatewayServer.Start(ns.Seconds(1.0))
        gatewayServer.Stop(ns.Seconds(15.0))
        gatewayObjects[zIdx].registerApp(gatewayServer)

        gatewayClient = ns.UdpEchoClientHelper(cloudUplinkIps[zIdx].ConvertTo(), cloudPort)
        gatewayClient.SetAttribute("MaxPackets", ns.UintegerValue(5))
        gatewayClient.SetAttribute("Interval", ns.TimeValue(ns.Seconds(2.0)))
        gatewayClient.SetAttribute("PacketSize", ns.UintegerValue(256))
        gatewayApp =gatewayClient.Install(zoneGatewayContainer.Get(zIdx))
        gatewayApp.Start(ns.Seconds(3.0))
        gatewayApp.Stop(ns.Seconds(14.0))
        gatewayObjects[zIdx].registerApp(gatewayApp)

        zoneSensors = zoneSensorContainers[zIdx]

        for sIdx in range (sensorsPerZone):
            sensorClient = ns.UdpEchoClientHelper(zoneGatewayIps[zIdx].ConvertTo(), zonePort)
            sensorClient.SetAttribute("MaxPackets", ns.UintegerValue(600))
            sensorClient.SetAttribute("Interval", ns.TimeValue(ns.MilliSeconds(20)))
            sensorClient.SetAttribute("PacketSize", ns.UintegerValue(512))
            sApp = sensorClient.Install(zoneSensors.Get(sIdx))
            sApp.Start(ns.Seconds(2.0))
            sApp.Stop(ns.Seconds(14.0))
            gatewayObjects[zIdx].downstreamSensors[sIdx].registerApp(sApp)
    wanHelper.EnablePcapAll(f"{tracePrefix}WanTrace")
    zoneLanHelper.EnablePcapAll(f"{tracePrefix}ZoneTrace")

    return{
        "cloudObject": cloudObject,
        "gatewayObjects": gatewayObjects,
        "sensorObjects": sensorObjects,
        "dosTargetIp": zoneGatewayIps[0],
        "dosTargetPort": zonePort,
    }

def runFine():
    buildFine(zoneCount=3, sensorsPerZone=2)
    ns.Simulator.Stop(ns.Seconds(16.0))
    ns.Simulator.Run()
    ns.Simulator.Destroy()

if __name__ == "__main__":
    runFine()