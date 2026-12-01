from ns import ns

ns.Simulator.Init()

nodes = ns.NodeContainer()

nodes.Create(5)

internet = ns.InternetStackHelper()
internet.Install(nodes)
