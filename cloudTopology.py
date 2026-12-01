from ns import ns
from nodes import SensorNode, CloudServer


def buildCloud(sensorCount=6, tracePrefix="results/cloud_baseline"):
    cloudContainer = ns.NodeContainer()
    cloudContainer.Create(1)

    routerContainer = ns.NodeContainer()
    routerContainer.Create(1)

    sensorContainer = ns.NodeContainer()
    sensorContainer.Create(sensorCount)

    cloudObject = CloudServer(nodeID=0)
    sensorObjects = []
    for idx in range(sensorCount):
        sensor = SensorNode(nodeID=idx + 1)
        sensor.nsNode = sensorContainer.Get(idx)
        sensorObjects.append(sensor)

    internetStack = ns.InternetStackHelper()
    internetStack.Install(cloudContainer)
    internetStack.Install(routerContainer)
    internetStack.Install(sensorContainer)

    # Shared Site WAN Uplink (Cloud <-> Border Router) with FIFO bottleneck
    wanHelper = ns.PointToPointHelper()
    wanHelper.SetDeviceAttribute("DataRate", ns.StringValue("2Mbps"))
    wanHelper.SetChannelAttribute("Delay", ns.StringValue("50ms"))
    wanHelper.SetQueue("ns3::DropTailQueue", "MaxSize", ns.StringValue("10p"))

    wanNodes = ns.NodeContainer()
    wanNodes.Add(cloudContainer.Get(0))
    wanNodes.Add(routerContainer.Get(0))
    wanDevices = wanHelper.Install(wanNodes)

    tch = ns.TrafficControlHelper()
    tch.SetRootQueueDisc("ns3::FifoQueueDisc", "MaxSize", ns.StringValue("10p"))
    tch.Install(wanDevices)

    ipHelper = ns.Ipv4AddressHelper()
    ipHelper.SetBase(ns.Ipv4Address("10.1.1.0"), ns.Ipv4Mask("255.255.255.0"))
    wanInterfaces = ipHelper.Assign(wanDevices)
    cloudIp = wanInterfaces.GetAddress(0)

    # Local Factory LAN (Border Router <-> All 6 Sensors)
    lanHelper = ns.CsmaHelper()
    lanHelper.SetChannelAttribute("DataRate", ns.StringValue("100Mbps"))
    lanHelper.SetChannelAttribute("Delay", ns.TimeValue(ns.MilliSeconds(2)))

    lanNodes = ns.NodeContainer()
    lanNodes.Add(routerContainer.Get(0))
    lanNodes.Add(sensorContainer)
    lanDevices = lanHelper.Install(lanNodes)

    ipHelper.SetBase(ns.Ipv4Address("192.168.10.0"), ns.Ipv4Mask("255.255.255.0"))
    ipHelper.Assign(lanDevices)

    ns.Ipv4GlobalRoutingHelper.PopulateRoutingTables()

    # Cloud Echo Server
    echoPort = 9
    echoServer = ns.UdpEchoServerHelper(echoPort)
    serverApps = echoServer.Install(cloudContainer.Get(0))
    serverApps.Start(ns.Seconds(1.0))
    serverApps.Stop(ns.Seconds(15.0))

    # Benign Telemetry (50 pkt/s per sensor across the shared WAN)
    for idx in range(sensorCount):
        echoClient = ns.UdpEchoClientHelper(cloudIp.ConvertTo(), echoPort)
        echoClient.SetAttribute("MaxPackets", ns.UintegerValue(600))
        echoClient.SetAttribute("Interval", ns.TimeValue(ns.MilliSeconds(20)))
        echoClient.SetAttribute("PacketSize", ns.UintegerValue(512))
        clientApps = echoClient.Install(sensorContainer.Get(idx))
        clientApps.Start(ns.Seconds(2.0))
        clientApps.Stop(ns.Seconds(14.0))

    wanHelper.EnablePcapAll(f"{tracePrefix}WanTrace")

    return {
        "cloudObject": cloudObject,
        "gatewayObjects": [],
        "sensorObjects": sensorObjects,
        "cloudContainer": cloudContainer,
        "sensorContainer": sensorContainer,
        "dosTargetIp": cloudIp,
        "dosTargetPort": echoPort,
    }


def runCloudSimulation():
    buildCloud(sensorCount=6)
    ns.Simulator.Stop(ns.Seconds(16.0))
    ns.Simulator.Run()
    ns.Simulator.Destroy()


if __name__ == "__main__":
    runCloudSimulation()