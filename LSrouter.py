import json
import heapq
from router import Router
from packet import Packet


class LSrouter(Router):
    """Link state routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0
        self.seq_num = 0
        self.neighbors = {}
        self.lsdb = {}
        self.forwarding_table = {}

    def _run_dijkstra(self):
        addr_to_port = {n_addr: port for port, (n_addr, _) in self.neighbors.items()}

        pq = [(0, self.addr, None)]
        visited = {}
        new_forwarding = {}

        while pq:
            cost, u, first_hop = heapq.heappop(pq)
            if u in visited:
                continue
            visited[u] = cost

            if u != self.addr and first_hop in addr_to_port:
                new_forwarding[u] = addr_to_port[first_hop]

            if u in self.lsdb:
                _, links = self.lsdb[u]
                for v, weight in links.items():
                    if v in visited:
                        continue
                    if v in self.lsdb and u not in self.lsdb[v][1]:
                        continue
                    next_first_hop = v if u == self.addr else first_hop
                    heapq.heappush(pq, (cost + weight, v, next_first_hop))

        self.forwarding_table = new_forwarding

    def _flood_packet(self, src_addr, content, exclude_port=None):
        for port, (neighbor_addr, _) in self.neighbors.items():
            if port != exclude_port:
                pkt = Packet(Packet.ROUTING, src_addr, neighbor_addr, content)
                self.send(port, pkt)

    def _broadcast_own_lsp(self, increment_seq=True):
        if increment_seq:
            self.seq_num += 1
        links = {n_addr: cost for _, (n_addr, cost) in self.neighbors.items()}
        self.lsdb[self.addr] = (self.seq_num, links)
        content = json.dumps({"seq": self.seq_num, "links": links})
        self._flood_packet(self.addr, content, exclude_port=None)

    def handle_packet(self, port, packet):
        if packet.is_traceroute:
            if packet.dst_addr in self.forwarding_table:
                self.send(self.forwarding_table[packet.dst_addr], packet)
        else:
            src = packet.src_addr
            if src == self.addr:
                return

            data = json.loads(packet.content)
            seq = data["seq"]
            links = data["links"]

            if src not in self.lsdb or seq > self.lsdb[src][0]:
                self.lsdb[src] = (seq, links)
                self._flood_packet(src, packet.content, exclude_port=port)
                self._run_dijkstra()

    def handle_new_link(self, port, endpoint, cost):
        self.neighbors[port] = (endpoint, cost)
        self._broadcast_own_lsp(increment_seq=True)
        self._run_dijkstra()

    def handle_remove_link(self, port):
        if port in self.neighbors:
            self.neighbors.pop(port)
            self._broadcast_own_lsp(increment_seq=True)
            self._run_dijkstra()

    def handle_time(self, time_ms):
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._broadcast_own_lsp(increment_seq=False)

    def __repr__(self):
        return f"LSrouter(addr={self.addr}, table={self.forwarding_table})"