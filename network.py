import socket
import threading
import pickle
import socket
import threading
import pickle
import struct
import urllib.request
import miniupnpc

class NetworkManager:
    """Handles network communication for both Host and Client."""
    def __init__(self, is_host, ip=None, port=None):
        self.is_host = is_host
        self.ip = ip
        self.port = port
        self.public_ip = None
        self.upnp_status = "Not attempted"
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn = None # The connection object (for Host: client_socket, for Client: self.socket)
        self.connected = False
        self.received_data = []
        self.lock = threading.Lock()
        
    def start_host(self):
        """Starts the server and waits for a connection."""
        try:
            # Bind to all interfaces if no IP specified, or specific IP
            bind_ip = self.ip if self.ip else "0.0.0.0"
            # If port is 0, OS picks a random port
            bind_port = self.port if self.port else 0
            
            self.socket.bind((bind_ip, bind_port))
            self.socket.listen(1)
            
            # Update port if we let OS pick
            self.port = self.socket.getsockname()[1]
            self.ip = socket.gethostbyname(socket.gethostname())
            
            # Attempt UPnP and Public IP
            self.public_ip = self.get_public_ip()
            self.upnp_status = self.setup_upnp(self.port)
            
            print(f"Host started on Local: {self.ip}:{self.port}, Public: {self.public_ip}, UPnP: {self.upnp_status}")
            
            # Accept in a separate thread to not block UI? 
            # Or call accept() which blocks. 
            # For UI responsiveness, we should run this in a thread.
            threading.Thread(target=self._accept_client, daemon=True).start()
            return True
        except Exception as e:
            print(f"Error starting host: {e}")
            return False

    def _accept_client(self):
        try:
            self.conn, addr = self.socket.accept()
            print(f"Client connected from {addr}")
            self.connected = True
            # Start listening loop
            threading.Thread(target=self._listen, daemon=True).start()
        except OSError:
            # Socket closed (normal when stopping host)
            pass
        except Exception as e:
            print(f"Error accepting client: {e}")

    def connect_to_host(self):
        """Connects to a host server."""
        try:
            self.socket.connect((self.ip, self.port))
            self.conn = self.socket
            self.connected = True
            print(f"Connected to host at {self.ip}:{self.port}")
            # Start listening loop
            threading.Thread(target=self._listen, daemon=True).start()
            return True
        except Exception as e:
            print(f"Error connecting to host: {e}")
            return False

    def _listen(self):
        """Background thread to listen for incoming data."""
        while self.connected:
            try:
                # We use a simple protocol: 4 bytes length prefix + pickled data
                # Read length
                length_data = self._recv_all(4)
                if not length_data:
                    break
                
                length = struct.unpack("!I", length_data)[0]
                
                # Read data
                data = self._recv_all(length)
                if not data:
                    break
                
                message = pickle.loads(data)
                
                with self.lock:
                    self.received_data.append(message)
                    
            except Exception as e:
                print(f"Connection error: {e}")
                self.connected = False
                break
        
        print("Disconnected.")
        self.connected = False
        if self.conn:
            self.conn.close()

    def _recv_all(self, n):
        """Helper to receive exactly n bytes."""
        data = b""
        while len(data) < n:
            packet = self.conn.recv(n - len(data))
            if not packet:
                return None
            data += packet
        return data

    def send(self, message):
        """Sends a message (any picklable object) to the other party."""
        if not self.connected or not self.conn:
            return False
            
        try:
            data = pickle.dumps(message)
            length = struct.pack("!I", len(data))
            self.conn.sendall(length + data)
            return True
        except Exception as e:
            print(f"Error sending data: {e}")
            self.connected = False
            return False

    def get_messages(self):
        """Returns all received messages and clears the buffer."""
        with self.lock:
            messages = list(self.received_data)
            self.received_data.clear()
            return messages

    def get_public_ip(self):
        """Retrieves the public IP address."""
        try:
            return urllib.request.urlopen('https://api.ipify.org').read().decode('utf8')
        except Exception as e:
            print(f"Error getting public IP: {e}")
            return "Unknown"

    def setup_upnp(self, port):
        """Attempts to forward the port using UPnP."""
        try:
            upnp = miniupnpc.UPnP()
            upnp.discoverdelay = 200
            upnp.discover()
            upnp.selectigd()
            
            # Add port mapping
            # external_port, protocol, internal_host, internal_port, desc, remote_host, lease_duration
            upnp.addportmapping(port, 'TCP', upnp.lanaddr, port, 'HexGame', '', 0)
            return "Success"
        except Exception as e:
            print(f"UPnP Error: {e}")
            return "Failed"

    def close(self):
        self.connected = False
        if self.conn:
            self.conn.close()
        if self.socket:
            self.socket.close()
