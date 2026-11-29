import json
from router import Router
from packet import Packet

INFINITY = 16


class DVrouter(Router):
    """Distance vector routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.routing_table = {self.addr: (0, None)}
        self.neighbors = {}
        self.neighbor_vectors = {}

    def _recompute_routes(self):
        old_table = self.routing_table.copy()
        new_table = {self.addr: (0, None)}

        all_dests = set()
        for neighbor_addr, _ in self.neighbors.values():
            all_dests.add(neighbor_addr)
        for vec in self.neighbor_vectors.values():
            all_dests.update(vec.keys())

        for dest in all_dests:
            if dest == self.addr:
                continue

            best_cost = INFINITY
            best_port = None

            for port, (neighbor_addr, link_cost) in self.neighbors.items():
                if neighbor_addr == dest:
                    cost = link_cost
                else:
                    n_vec = self.neighbor_vectors.get(neighbor_addr, {})
                    neighbor_to_dest = n_vec.get(dest, INFINITY)
                    cost = link_cost + neighbor_to_dest

                if cost < best_cost:
                    best_cost = cost
                    best_port = port

            if best_cost < INFINITY:
                new_table[dest] = (best_cost, best_port)

        self.routing_table = new_table
        return self.routing_table != old_table

    def _broadcast_vector(self):
        for port, (neighbor_addr, _) in self.neighbors.items():
            vec_to_send = {}
            for dest, (cost, next_port) in self.routing_table.items():
                if next_port == port and dest != neighbor_addr:
                    vec_to_send[dest] = INFINITY
                else:
                    vec_to_send[dest] = cost

            content = json.dumps(vec_to_send)
            pkt = Packet(Packet.ROUTING, self.addr, neighbor_addr, content)
            self.send(port, pkt)

    def handle_packet(self, port, packet):
        if packet.is_traceroute:
            if packet.dst_addr in self.routing_table:
                _, next_port = self.routing_table[packet.dst_addr]
                if next_port is not None:
                    self.send(next_port, packet)
        else:
            if port in self.neighbors:
                neighbor_addr, _ = self.neighbors[port]
                received_vec = json.loads(packet.content)
                self.neighbor_vectors[neighbor_addr] = received_vec
                if self._recompute_routes():
                    self._broadcast_vector()

    def handle_new_link(self, port, endpoint, cost):
        self.neighbors[port] = (endpoint, cost)
        if endpoint not in self.neighbor_vectors:
            self.neighbor_vectors[endpoint] = {}
        if self._recompute_routes():
            self._broadcast_vector()

    def handle_remove_link(self, port):
        if port in self.neighbors:
            neighbor_addr, _ = self.neighbors.pop(port)
            self.neighbor_vectors.pop(neighbor_addr, None)
            if self._recompute_routes():
                self._broadcast_vector()

    def handle_time(self, time_ms):
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._broadcast_vector()

    def __repr__(self):
        return f"DVrouter(addr={self.addr}, table={self.routing_table})"