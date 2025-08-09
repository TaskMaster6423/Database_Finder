import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import psutil
import threading
import sys

# Dictionary of common database-related process names
DB_PROCESS_NAMES = {
    "postgres": "PostgreSQL",
    "mysqld": "MySQL",
    "mongod": "MongoDB",
    "redis-server": "Redis",
    "sqlservr": "Microsoft SQL Server"
}

# Dictionary of standard and common ports for each database
# You can add your custom ports here to have them tracked
DB_KNOWN_PORTS = {
    "PostgreSQL": [5432],
    "MySQL": [3306, 3307, 3308, 33060],
    "MongoDB": [27017, 27018],
    "Redis": [6379],
    "Microsoft SQL Server": [1433]
}

class DatabasePortManager(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Database Port Manager")
        self.geometry("800x600")
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        try:
            self.icon_image = Image.new('RGBA', (1, 1))
            self.icon_photo = ImageTk.PhotoImage(self.icon_image)
            self.iconphoto(False, self.icon_photo)
        except Exception as e:
            print(f"Warning: Failed to load icon. {e}")

        self.main_frame = ttk.Frame(self, padding="10")
        self.main_frame.pack(expand=True, fill="both")

        self.create_widgets()

    def create_widgets(self):
        title_label = ttk.Label(self.main_frame, text="Database Port Manager", font=("Helvetica", 20, "bold"))
        title_label.pack(pady=10)

        self.notebook = ttk.Notebook(self.main_frame)
        self.notebook.pack(expand=True, fill="both", pady=10)

        # Tab 1: Database Information
        db_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(db_frame, text="Database Port Status")
        
        self.db_tree = ttk.Treeview(db_frame, columns=("Database", "Port", "Status", "PID"), show="headings")
        self.db_tree.heading("Database", text="Database/Service")
        self.db_tree.heading("Port", text="Port")
        self.db_tree.heading("Status", text="Status")
        self.db_tree.heading("PID", text="PID")
        self.db_tree.pack(expand=True, fill="both")
        
        # Tab 2: Overall Port Status
        ports_frame = ttk.Frame(self.notebook, padding="10")
        self.notebook.add(ports_frame, text="Overall Port Status")
        
        self.ports_tree = ttk.Treeview(ports_frame, columns=("Port", "Status", "PID", "Process Name"), show="headings")
        self.ports_tree.heading("Port", text="Port")
        self.ports_tree.heading("Status", text="Status")
        self.ports_tree.heading("PID", text="PID")
        self.ports_tree.heading("Process Name", text="Process Name")
        self.ports_tree.pack(expand=True, fill="both")

        # Status Bar
        self.status_label = ttk.Label(self, text="Ready.", relief=tk.SUNKEN, anchor=tk.W)
        self.status_label.pack(side=tk.BOTTOM, fill=tk.X)

        # Progress Bar
        self.progress_bar = ttk.Progressbar(self, orient="horizontal", mode="indeterminate")
        self.progress_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=10)
        
        refresh_button_frame = ttk.Frame(self)
        refresh_button_frame.pack(side=tk.BOTTOM, pady=5)
        
        self.refresh_button = ttk.Button(refresh_button_frame, text="Refresh", command=self.start_scan_thread)
        self.refresh_button.pack(side=tk.LEFT, padx=5)

        self.start_scan_thread()

    def start_scan_thread(self):
        self.status_label.config(text="Scanning in progress...")
        self.refresh_button.config(text="Scanning...", state=tk.DISABLED)
        self.progress_bar.start()

        scan_thread = threading.Thread(target=self.scan_and_update_gui)
        scan_thread.daemon = True
        scan_thread.start()

    def scan_and_update_gui(self):
        try:
            self.status_label.config(text="Scanning processes...")
            for i in self.db_tree.get_children():
                self.db_tree.delete(i)
            for i in self.ports_tree.get_children():
                self.ports_tree.delete(i)

            pid_to_info = {}
            for proc in psutil.process_iter(['name', 'pid']):
                pid_to_info[proc.info['pid']] = proc.info['name']

            self.status_label.config(text="Scanning network connections...")
            connections = psutil.net_connections(kind='inet')
            
            db_services_by_pid = {}
            all_listening_ports = {}
            
            for conn in connections:
                if conn.status == "LISTEN" and conn.laddr.port is not None:
                    port = conn.laddr.port
                    pid = conn.pid
                    process_name = pid_to_info.get(pid, "Unknown")
                    
                    if port not in all_listening_ports:
                        all_listening_ports[port] = {
                            "status": "In Use",
                            "pid": pid,
                            "process_name": process_name
                        }
                    
                    if pid not in db_services_by_pid:
                        for db_process, db_friendly_name in DB_PROCESS_NAMES.items():
                            if db_process in process_name.lower():
                                db_services_by_pid[pid] = {
                                    "db_name": db_friendly_name,
                                    "ports": [],
                                    "status": "Running",
                                    "pid": pid
                                }
                                break

                    if pid in db_services_by_pid:
                        if port not in db_services_by_pid[pid]["ports"]:
                             db_services_by_pid[pid]["ports"].append(port)
        
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            self.progress_bar.stop()
            self.status_label.config(text="Scan failed: Access Denied. Run as Administrator/sudo for full results.")
            self.refresh_button.config(text="Refresh", state=tk.NORMAL)
            
            os_hint = "Administrator" if sys.platform.startswith('win') else "sudo"
            messagebox.showwarning(
                "Permission Error",
                f"Could not access all process information. "
                f"Please run this program with {os_hint} to get a full list of database services."
            )
            return

        self.status_label.config(text="Updating GUI...")
        db_services_found_list = list(db_services_by_pid.values())
        found_db_names_set = set()
        for info in sorted(db_services_found_list, key=lambda x: x["ports"][0] if x["ports"] else 0):
            db_name = info["db_name"]
            pid = info["pid"]
            status = info["status"]
            found_db_names_set.add(db_name)
            
            for port in sorted(info["ports"]):
                self.db_tree.insert("", "end", values=(db_name, port, status, pid))

        all_db_names = set(DB_PROCESS_NAMES.values())
        not_running_dbs = all_db_names - found_db_names_set
        for db_name in sorted(list(not_running_dbs)):
            ports_to_show = DB_KNOWN_PORTS.get(db_name, ["N/A"])
            for port in sorted(ports_to_show):
                self.db_tree.insert("", "end", values=(db_name, port, "Not Running", "N/A"))

        used_ports = set(all_listening_ports.keys())
        all_db_ports_standard = {port for ports_list in DB_KNOWN_PORTS.values() for port in ports_list}
        
        for port, info in sorted(all_listening_ports.items()):
            self.ports_tree.insert("", "end", values=(
                port,
                info["status"],
                info["pid"],
                info["process_name"]
            ))

        for port in sorted(list(all_db_ports_standard - used_ports)):
            self.ports_tree.insert("", "end", values=(
                port,
                "Available",
                "N/A",
                "N/A"
            ))

        self.progress_bar.stop()
        self.status_label.config(text="Scan complete.")
        self.refresh_button.config(text="Refresh", state=tk.NORMAL)


if __name__ == "__main__":
    app = DatabasePortManager()
    app.mainloop()