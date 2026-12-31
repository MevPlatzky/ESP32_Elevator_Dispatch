# Ex3: End-to-End Design of a Smart Elevator System

**Institution:** Ariel University  
**Course:** Introduction to Software Engineering (aka: OOP, OOD)

---

## Goal
Design an end-to-end system for a smart elevator allocation system.

## Problem Statement
Given a multi-story building with a set of (smart) elevators, we would like to design a system for optimizing the allocation of an elevator upon a "call". The allocation should be done in real time (online), and the overall objective function should minimize the overall waiting time (the time between calling an elevator and getting to the destination).

We would like to design a system for smart elevators: simulator, optimization, and hardware (microcontrollers and wireless communication).

> **Note:** This assignment should be addressed as a system challenge: make sure you fully understand the problem state and the requirements.

---

## Features
- **Destination Dispatch Systems:** Instead of pressing an "up" or "down" button in the lobby (or any other floor), passengers select their target floor beforehand using a keypad, keycard, or mobile app. The system groups people going to the same or adjacent floors into the same elevator car, cutting down on unnecessary stops.
- **Sensors and Real-Time Monitoring:** Cabins are packed with sensors that track speed, position, weight load, vibrations, and door obstructions. This data ensures safe operation and feeds directly into the building's central control network.
- **AI and Traffic Algorithms:** Advanced software analyzes passenger patterns, rush-hour crowds, and peak traffic times to dynamically assign the best elevator car for every request.

---

## ToDo
1. Construct a repo.
2. Define the optimization problem of allocating an elevator upon requesting a destination floor.
3. High-level design: Define the main software components, assuming we want to both simulate the best method and actually implement it on a microcontroller (ESP32).
4. Low-level design: Define a detailed abstraction of the problem and define the main classes, and for each define the main public methods and parameters.
5. Design the allocation method.
6. Define a detailed list of all the simulation parameters — this should be agreed upon through the class (make it in a JSON format).
7. Define a time-based request allocation list: `time`, `src`, `target`. Define an auto-generator of time-based requests that takes the simulation JSON as input.
8. Implement a complete Simulation of a Building with a set of elevators and a List of time-based clients' requests (for elevators). The simulation should test the allocation method for optimizing total waiting time. The output allocation GUI is needed, but its design is open to your taste!
9. Define a testing strategy.
10. The output of the simulator should be the same format as the time-based request list, just with an allocation, and a line for each stop (with elevator ID).
11. Implement the allocation method on an ESP microcontroller, which should connect to your (PC) simulator via BLE or WiFi: the PC (simulator) sends a source-destination request to the ESP.
12. Conclude the assignment; write down a short description of the results.

---

## Guidelines — Q & A
1. **Can you construct a repo with all the JSON formats, public benchmarks, etc.?**  
   **Ans:** Sure, see: https://github.com/aviya1221/ASG_3OOP_Algortihms (for more information: `aviya1221@gmail.com`).
