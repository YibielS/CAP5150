# CAP5150: IIoT Variable Granularity Security Simulation

A Python-based **NS-3** simulation framework for evaluating Industrial Internet of Things (IIoT) cyber resilience across three network topologies: **Cloud-Centralized**, **Edge-Heavy**, and **Fine-Granularity**.

The project benchmarks each architecture against Credential Access, Lateral Movement, and Network DoS attacks using a dual-layer telemetry pipeline (CSV event logging and `tshark` PCAP analysis). Results show that transitioning from Cloud-Centralized to Fine-Granularity reduces lateral movement blast radius from 100.0% to 20.0%, cuts credential-access MTTR by 78.8%, and improves plant-wide DoS availability from 74.37% to 99.17%.

**Requirements:** NS-3 (with Python bindings/`cppyy`), Python 3, and `tshark`.
```[cite: 1, 2]
