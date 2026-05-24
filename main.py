import logging
import os
import sys
import threading
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from email_sender import EmailSender, MIN_INTERVAL_SECONDS
from utils import ensure_app_directories, load_config, parse_recipient_emails, save_config, validate_email


class EmailApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Cold Email Sender")
        self.root.geometry("1040x800")
        self.root.minsize(960, 720)
        self.root.configure(bg="#e9eff5")

        if getattr(sys, "frozen", False):
            app_data_root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
            self.base_dir = os.path.join(app_data_root, "RecruitersColdEmailSender")
        else:
            self.base_dir = os.path.dirname(os.path.abspath(__file__))
        paths = ensure_app_directories(self.base_dir)
        self.config_path = paths["config_file"]
        self.log_path = paths["log_file"]
        self.report_path = os.path.join(paths["logs_dir"], "email_report.txt")
        self.last_report_available = False

        self.logger = self._setup_logger(self.log_path)
        self.sender = EmailSender(self.logger)
        self.config_data = load_config(self.config_path)

        self.sender_name_var = tk.StringVar()
        self.sender_email_var = tk.StringVar()
        self.app_password_var = tk.StringVar()
        self.subject_var = tk.StringVar()
        self.attachment_var = tk.StringVar()
        self.interval_var = tk.StringVar(value=str(MIN_INTERVAL_SECONDS))
        self.progress_text_var = tk.StringVar(value="Ready")
        self.template_name_var = tk.StringVar()
        self.selected_template_var = tk.StringVar()

        self._configure_style()
        self._build_ui()
        self._populate_initial_data()
        self.root.bind("<Configure>", self._on_root_resize)

    def _setup_logger(self, log_file: str) -> logging.Logger:
        logger = logging.getLogger("email_app")
        logger.setLevel(logging.INFO)
        logger.propagate = False

        if not logger.handlers:
            handler = logging.FileHandler(log_file, encoding="utf-8")
            formatter = logging.Formatter("%(asctime)s | %(message)s")
            handler.setFormatter(formatter)
            logger.addHandler(handler)

        return logger

    def _configure_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("App.TFrame", background="#e9eff5")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("TLabelframe", background="#ffffff", bordercolor="#ccd8e4")
        style.configure("TLabelframe.Label", background="#ffffff", foreground="#10324a", font=("Segoe UI Semibold", 10))
        style.configure("Title.TLabel", background="#e9eff5", foreground="#0b2d45", font=("Segoe UI Semibold", 22))
        style.configure("SubTitle.TLabel", background="#e9eff5", foreground="#486377", font=("Segoe UI", 10))
        style.configure("Footer.TLabel", background="#e9eff5", foreground="#5f7688", font=("Segoe UI", 9))
        style.configure("Field.TLabel", background="#ffffff", foreground="#21455e", font=("Segoe UI", 10))
        style.configure("Hint.TLabel", background="#ffffff", foreground="#647d91", font=("Segoe UI", 9))
        style.configure("TButton", font=("Segoe UI", 10), padding=8)
        style.configure("Primary.TButton", font=("Segoe UI Semibold", 10), padding=10)
        style.map(
            "Primary.TButton",
            background=[("!disabled", "#0f5c8a"), ("active", "#0a4c73"), ("disabled", "#9cb3c3")],
            foreground=[("!disabled", "#ffffff"), ("disabled", "#e7eef3")],
        )
        style.configure("Report.TButton", font=("Segoe UI Semibold", 10), padding=9)
        style.map(
            "Report.TButton",
            background=[("!disabled", "#1f6f4a"), ("active", "#195a3c"), ("disabled", "#aac6b8")],
            foreground=[("!disabled", "#ffffff"), ("disabled", "#eef5f1")],
        )

    def _build_ui(self) -> None:
        app_frame = ttk.Frame(self.root, style="App.TFrame")
        app_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(app_frame, bg="#e9eff5", highlightthickness=0)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(app_frame, orient=tk.VERTICAL, command=canvas.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.configure(yscrollcommand=scrollbar.set)

        container = ttk.Frame(canvas, style="App.TFrame", padding=(20, 16, 20, 20))
        self._canvas_window_id = canvas.create_window((0, 0), window=container, anchor="nw")
        self._main_canvas = canvas

        container.bind("<Configure>", self._on_container_configure)
        canvas.bind("<Configure>", self._on_canvas_configure)
        canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        ttk.Label(container, text="Recruiters Cold email sender", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            container,
            text="Send personalized cold emails, manage candidate profiles, and track sent/unsent outcomes.",
            style="SubTitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 14))

        card = ttk.Frame(container, style="Card.TFrame", padding=16)
        card.grid(row=2, column=0, sticky="nsew")

        self.form_section = ttk.LabelFrame(card, text="Campaign Details", padding=10)
        self.form_section.grid(row=0, column=0, sticky="nsew")

        self.left_panel = ttk.Frame(self.form_section, style="Card.TFrame")
        self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.right_panel = ttk.Frame(self.form_section, style="Card.TFrame")
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        ttk.Label(self.left_panel, text="Sender Name", style="Field.TLabel").grid(row=0, column=0, sticky="w", pady=6)
        ttk.Entry(self.left_panel, textvariable=self.sender_name_var, width=52).grid(
            row=0, column=1, columnspan=2, sticky="ew", pady=6
        )

        ttk.Label(self.left_panel, text="Sender Email", style="Field.TLabel").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(self.left_panel, textvariable=self.sender_email_var, width=52).grid(
            row=1, column=1, columnspan=2, sticky="ew", pady=6
        )

        ttk.Label(self.left_panel, text="App Password", style="Field.TLabel").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(self.left_panel, textvariable=self.app_password_var, show="*", width=52).grid(
            row=2, column=1, columnspan=2, sticky="ew", pady=6
        )

        ttk.Label(self.left_panel, text="Subject", style="Field.TLabel").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(self.left_panel, textvariable=self.subject_var, width=52).grid(
            row=3, column=1, columnspan=2, sticky="ew", pady=6
        )

        ttk.Label(self.left_panel, text="Email Body", style="Field.TLabel").grid(row=4, column=0, sticky="nw", pady=6)
        self.body_text = tk.Text(
            self.left_panel,
            height=14,
            wrap=tk.WORD,
            bg="#f8fbff",
            fg="#112f44",
            insertbackground="#112f44",
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 10),
            padx=8,
            pady=8,
        )
        self.body_text.grid(row=4, column=1, sticky="nsew", pady=6)
        body_scrollbar = ttk.Scrollbar(self.left_panel, orient=tk.VERTICAL, command=self.body_text.yview)
        body_scrollbar.grid(row=4, column=2, sticky="ns", pady=6)
        self.body_text.configure(yscrollcommand=body_scrollbar.set)

        ttk.Label(self.right_panel, text="Recruiter Emails (comma/newline separated)", style="Field.TLabel").grid(
            row=0, column=0, sticky="w", pady=(6, 2)
        )
        self.recruiter_text = tk.Text(
            self.right_panel,
            height=8,
            wrap=tk.WORD,
            bg="#f8fbff",
            fg="#112f44",
            insertbackground="#112f44",
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 10),
            padx=8,
            pady=8,
        )
        self.recruiter_text.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        recruiter_scrollbar = ttk.Scrollbar(self.right_panel, orient=tk.VERTICAL, command=self.recruiter_text.yview)
        recruiter_scrollbar.grid(row=1, column=1, sticky="ns", pady=(0, 8))
        self.recruiter_text.configure(yscrollcommand=recruiter_scrollbar.set)

        ttk.Label(self.right_panel, text="Attachment", style="Field.TLabel").grid(row=2, column=0, sticky="w", pady=(4, 2))
        attachment_row = ttk.Frame(self.right_panel, style="Card.TFrame")
        attachment_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Entry(attachment_row, textvariable=self.attachment_var, state="readonly").pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )
        ttk.Button(attachment_row, text="Browse", command=self.pick_attachment, width=10).pack(
            side=tk.LEFT, padx=(8, 0)
        )

        ttk.Label(self.right_panel, text="Interval (seconds)", style="Field.TLabel").grid(row=4, column=0, sticky="w", pady=(2, 2))
        interval_row = ttk.Frame(self.right_panel, style="Card.TFrame")
        interval_row.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Entry(interval_row, textvariable=self.interval_var, width=10).pack(side=tk.LEFT)
        ttk.Label(interval_row, text="Minimum 5 seconds (auto-enforced)", style="Hint.TLabel").pack(
            side=tk.LEFT, padx=(10, 0)
        )

        btn_frame = ttk.Frame(self.right_panel, style="Card.TFrame")
        btn_frame.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(2, 6))
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=1)

        self.send_btn = ttk.Button(
            btn_frame,
            text="Send Emails",
            style="Primary.TButton",
            command=self.on_send_clicked,
        )
        self.send_btn.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 6))

        ttk.Button(btn_frame, text="Clear Fields", command=self.clear_fields).grid(
            row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 6)
        )
        self.report_btn = ttk.Button(
            btn_frame,
            text="Open Report",
            style="Report.TButton",
            command=self.open_report,
            state=tk.DISABLED,
        )
        self.report_btn.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.progress_bar = ttk.Progressbar(self.right_panel, orient=tk.HORIZONTAL, mode="determinate")
        self.progress_bar.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(4, 3))

        ttk.Label(self.right_panel, textvariable=self.progress_text_var, style="Hint.TLabel").grid(
            row=8, column=0, columnspan=2, sticky="w", pady=(0, 2)
        )

        template_section = ttk.LabelFrame(card, text="Candidate Manager", padding=10)
        template_section.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        ttk.Label(template_section, text="Candidate Name", style="Field.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(template_section, textvariable=self.template_name_var, width=30).grid(
            row=0, column=1, sticky="ew", padx=(8, 10), pady=4
        )
        ttk.Button(template_section, text="Save Candidate", command=self.save_named_template).grid(
            row=0, column=2, sticky="ew", pady=4
        )

        ttk.Label(template_section, text="Load Candidate", style="Field.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.template_combo = ttk.Combobox(
            template_section,
            textvariable=self.selected_template_var,
            state="readonly",
            width=28,
        )
        self.template_combo.grid(row=1, column=1, sticky="ew", padx=(8, 10), pady=4)
        ttk.Button(template_section, text="Load Selected", command=self.load_selected_template).grid(
            row=1, column=2, sticky="ew", pady=4
        )
        ttk.Label(
            template_section,
            text="Each candidate stores sender name, sender email, app password, subject, and body.",
            style="Hint.TLabel",
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))

        template_section.columnconfigure(1, weight=1)

        footer_frame = ttk.Frame(container, style="App.TFrame")
        footer_frame.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(footer_frame, text="© All Rights Reserved", style="Footer.TLabel").pack(side=tk.LEFT)
        ttk.Label(footer_frame, text="Developed by - Akash Pawar", style="Footer.TLabel").pack(side=tk.RIGHT)

        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)
        card.columnconfigure(0, weight=1)
        card.rowconfigure(0, weight=1)
        self.form_section.columnconfigure(0, weight=3)
        self.form_section.columnconfigure(1, weight=2)
        self.form_section.rowconfigure(0, weight=1)
        self.left_panel.columnconfigure(1, weight=1)
        self.left_panel.rowconfigure(4, weight=1, minsize=170)
        self.right_panel.columnconfigure(0, weight=1)
        self.right_panel.rowconfigure(1, weight=1, minsize=145)
        attachment_row.columnconfigure(0, weight=1)
        self._layout_mode = ""
        self._apply_layout_mode("split")

    def _on_container_configure(self, _event=None) -> None:
        if hasattr(self, "_main_canvas"):
            self._main_canvas.configure(scrollregion=self._main_canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        if hasattr(self, "_main_canvas"):
            self._main_canvas.itemconfig(self._canvas_window_id, width=event.width)

    def _on_mousewheel(self, event) -> None:
        if hasattr(self, "_main_canvas"):
            self._main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_root_resize(self, _event=None) -> None:
        width = self.root.winfo_width()
        if width < 1180:
            self._apply_layout_mode("stacked")
        else:
            self._apply_layout_mode("split")

    def _apply_layout_mode(self, mode: str) -> None:
        if getattr(self, "_layout_mode", "") == mode:
            return

        self.left_panel.grid_forget()
        self.right_panel.grid_forget()

        if mode == "stacked":
            self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 0), pady=(0, 10))
            self.right_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 0), pady=(0, 0))
            self.form_section.columnconfigure(0, weight=1)
            self.form_section.columnconfigure(1, weight=0)
            self.form_section.rowconfigure(0, weight=1)
            self.form_section.rowconfigure(1, weight=1)
        else:
            self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 0))
            self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=(0, 0))
            self.form_section.columnconfigure(0, weight=3)
            self.form_section.columnconfigure(1, weight=2)
            self.form_section.rowconfigure(0, weight=1)
            self.form_section.rowconfigure(1, weight=0)

        self._layout_mode = mode

    def _sync_current_fields_to_config(self) -> None:
        self.config_data["sender_name"] = self.sender_name_var.get().strip()
        self.config_data["sender_email"] = self.sender_email_var.get().strip()
        self.config_data["app_password"] = self.app_password_var.get().strip()
        self.config_data["subject"] = self.subject_var.get().strip()
        self.config_data["body"] = self.body_text.get("1.0", tk.END).strip()

    def _set_fields_from_data(self, data) -> None:
        self.sender_name_var.set(str(data.get("sender_name", "")))
        self.sender_email_var.set(str(data.get("sender_email", "")))
        self.app_password_var.set(str(data.get("app_password", "")))
        self.subject_var.set(str(data.get("subject", "")))
        self.body_text.delete("1.0", tk.END)
        self.body_text.insert("1.0", str(data.get("body", "")))

    def _refresh_template_dropdown(self) -> None:
        templates = self.config_data.get("templates", {})
        names = sorted(templates.keys(), key=str.lower)
        self.template_combo["values"] = names

        if names:
            current = self.selected_template_var.get().strip()
            if current not in names:
                self.selected_template_var.set(names[0])
        else:
            self.selected_template_var.set("")

    def _populate_initial_data(self) -> None:
        self.config_data = load_config(self.config_path)
        self._set_fields_from_data(self.config_data)
        self._refresh_template_dropdown()

        last_template = str(self.config_data.get("last_template", "")).strip()
        templates = self.config_data.get("templates", {})
        if last_template and last_template in templates:
            self.selected_template_var.set(last_template)
            self.template_name_var.set(last_template)
            self.load_selected_template(show_popup=False)
        elif self.selected_template_var.get().strip():
            self.template_name_var.set(self.selected_template_var.get().strip())

    def pick_attachment(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Select attachment",
            filetypes=[("All Files", "*.*"), ("PDF Files", "*.pdf")],
        )
        if file_path:
            self.attachment_var.set(file_path)

    def clear_fields(self) -> None:
        self.sender_name_var.set("")
        self.sender_email_var.set("")
        self.app_password_var.set("")
        self.subject_var.set("")
        self.attachment_var.set("")
        self.interval_var.set(str(MIN_INTERVAL_SECONDS))
        self.recruiter_text.delete("1.0", tk.END)
        self.body_text.delete("1.0", tk.END)
        self.progress_bar["value"] = 0
        self.progress_text_var.set("Ready")
        self.template_name_var.set("")

    def save_named_template(self) -> None:
        template_name = self.template_name_var.get().strip()
        if not template_name:
            messagebox.showerror("Candidate Error", "Please enter a candidate name.")
            return

        template_payload = {
            "sender_name": self.sender_name_var.get().strip(),
            "sender_email": self.sender_email_var.get().strip(),
            "app_password": self.app_password_var.get().strip(),
            "subject": self.subject_var.get().strip(),
            "body": self.body_text.get("1.0", tk.END).strip(),
        }

        self._sync_current_fields_to_config()
        templates = self.config_data.setdefault("templates", {})
        templates[template_name] = template_payload
        self.config_data["last_template"] = template_name

        try:
            save_config(self.config_path, self.config_data)
            self._refresh_template_dropdown()
            self.selected_template_var.set(template_name)
            messagebox.showinfo("Saved", f"Candidate '{template_name}' saved successfully.")
        except OSError as ex:
            messagebox.showerror("Save Error", f"Failed to save candidate profile: {ex}")

    def load_selected_template(self, show_popup: bool = True) -> None:
        template_name = self.selected_template_var.get().strip()
        if not template_name:
            messagebox.showerror("Candidate Error", "Please select a candidate to load.")
            return

        templates = self.config_data.get("templates", {})
        template_data = templates.get(template_name)
        if not template_data:
            messagebox.showerror("Candidate Error", "Selected candidate does not exist.")
            return

        self._set_fields_from_data(template_data)
        self.template_name_var.set(template_name)
        self.config_data["last_template"] = template_name
        self._sync_current_fields_to_config()

        try:
            save_config(self.config_path, self.config_data)
        except OSError:
            pass

        if show_popup:
            messagebox.showinfo("Loaded", f"Candidate '{template_name}' loaded successfully.")

    def _set_sending_state(self, is_sending: bool) -> None:
        self.send_btn.config(state=tk.DISABLED if is_sending else tk.NORMAL)

    def open_report(self) -> None:
        if not self.last_report_available or not os.path.isfile(self.report_path):
            messagebox.showinfo("Report", "No report available yet. Send emails first.")
            return

        try:
            if os.name == "nt":
                os.startfile(self.report_path)
            else:
                messagebox.showinfo("Report", f"Report path:\n{self.report_path}")
        except OSError as ex:
            messagebox.showerror("Report Error", f"Unable to open report file: {ex}")

    def _write_report_file(self, payload, result) -> None:
        sent = result.get("sent", [])
        failed = result.get("failed", [])
        run_status = "SUCCESS" if result.get("success") else "FAILED"

        lines = [
            "Email Sending Report",
            "=" * 60,
            f"Generated At: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Run Status: {run_status}",
            f"Sender Name: {payload['sender_name']}",
            f"Sender: {payload['sender_email']}",
            f"Subject: {payload['subject']}",
            f"Total Recipients: {result.get('total', len(payload['recipients']))}",
            f"Sent: {len(sent)}",
            f"Unsent/Failed: {len(failed)}",
            "",
            "Sent Emails",
            "-" * 60,
        ]

        if sent:
            lines.extend([f"- {email}" for email in sent])
        else:
            lines.append("- None")

        lines.extend([
            "",
            "Unsent/Failed Emails",
            "-" * 60,
        ])

        if failed:
            lines.extend([f"- {item['recipient']} | {item['error']}" for item in failed])
        else:
            lines.append("- None")

        with open(self.report_path, "w", encoding="utf-8") as report_file:
            report_file.write("\n".join(lines) + "\n")

        self.last_report_available = True
        self.report_btn.config(state=tk.NORMAL)

    def _validate_form(self):
        sender_name = self.sender_name_var.get().strip()
        sender_email = self.sender_email_var.get().strip()
        app_password = self.app_password_var.get().strip()
        subject = self.subject_var.get().strip()
        body = self.body_text.get("1.0", tk.END).strip()
        recipient_input = self.recruiter_text.get("1.0", tk.END).strip()
        attachment_path = self.attachment_var.get().strip() or None

        if not sender_name or not sender_email or not app_password or not recipient_input or not subject or not body:
            messagebox.showerror("Validation Error", "Please fill in all required fields.")
            return None

        if not validate_email(sender_email):
            messagebox.showerror("Validation Error", "Sender email format is invalid.")
            return None

        recipients = parse_recipient_emails(recipient_input)
        if not recipients:
            messagebox.showerror("Validation Error", "No recruiter emails found.")
            return None

        invalid_recipients = [email for email in recipients if not validate_email(email)]
        if invalid_recipients:
            messagebox.showerror(
                "Validation Error",
                "Invalid recruiter emails:\n" + "\n".join(invalid_recipients),
            )
            return None

        if attachment_path and not os.path.isfile(attachment_path):
            messagebox.showerror("Validation Error", "Selected attachment file does not exist.")
            return None

        try:
            interval = int(self.interval_var.get().strip())
            if interval <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation Error", "Interval must be a positive integer.")
            return None

        if interval < MIN_INTERVAL_SECONDS:
            interval = MIN_INTERVAL_SECONDS
            self.interval_var.set(str(MIN_INTERVAL_SECONDS))
            messagebox.showinfo(
                "Rate Limiting",
                f"Minimum interval is {MIN_INTERVAL_SECONDS} seconds. Interval has been updated.",
            )

        return {
            "sender_name": sender_name,
            "sender_email": sender_email,
            "app_password": app_password,
            "recipients": recipients,
            "subject": subject,
            "body": body,
            "attachment_path": attachment_path,
            "interval": interval,
        }

    def on_send_clicked(self) -> None:
        payload = self._validate_form()
        if not payload:
            return

        self._set_sending_state(True)
        self.last_report_available = False
        self.report_btn.config(state=tk.DISABLED)
        self.progress_bar["value"] = 0
        self.progress_bar["maximum"] = len(payload["recipients"])
        self.progress_text_var.set(f"Sending 0/{len(payload['recipients'])}...")

        thread = threading.Thread(target=self._send_worker, args=(payload,), daemon=True)
        thread.start()

    def _progress_update(self, current: int, total: int, recipient: str, status: str) -> None:
        self.progress_bar["value"] = current
        self.progress_text_var.set(f"Sending {current}/{total}... [{status}] {recipient}")

    def _send_worker(self, payload) -> None:
        def callback(current: int, total: int, recipient: str, status: str):
            self.root.after(0, self._progress_update, current, total, recipient, status)

        result = self.sender.send_bulk_emails(
            sender_name=payload["sender_name"],
            sender_email=payload["sender_email"],
            app_password=payload["app_password"],
            recipients=payload["recipients"],
            subject=payload["subject"],
            body=payload["body"],
            attachment_path=payload["attachment_path"],
            interval_seconds=payload["interval"],
            progress_callback=callback,
        )

        self.root.after(0, self._on_send_complete, payload, result)

    def _on_send_complete(self, payload, result) -> None:
        self._set_sending_state(False)

        try:
            self._write_report_file(payload, result)
        except OSError as ex:
            self.last_report_available = False
            self.report_btn.config(state=tk.DISABLED)
            messagebox.showerror("Report Error", f"Failed to write report file: {ex}")

        if not result.get("success"):
            error_message = result.get("error", "Unknown SMTP error")
            exception_details = result.get("exception", "")
            if exception_details:
                error_message = f"{error_message}\n\nDetails: {exception_details}"
            self.progress_text_var.set("Failed to send emails.")
            messagebox.showerror(
                "Send Error",
                error_message + "\n\nYou can click 'Open Report' to view sent/unsent details.",
            )
            return

        total = result.get("total", 0)
        success_count = result.get("success_count", 0)
        failed = result.get("failed", [])
        failed_count = len(failed)

        if failed_count == 0:
            self.progress_text_var.set(f"Completed. Sent {success_count}/{total} emails successfully.")
            messagebox.showinfo(
                "Success",
                f"All emails sent successfully.\nTotal Sent: {success_count}\n\nClick 'Open Report' to view details.",
            )
        else:
            self.progress_text_var.set(
                f"Completed with failures. Success: {success_count}, Failed: {failed_count}."
            )
            failed_lines = [f"{item['recipient']}: {item['error']}" for item in failed]
            messagebox.showwarning(
                "Completed with Failures",
                "Some emails failed to send.\n\n" + "\n".join(failed_lines[:10]),
            )


def main() -> None:
    root = tk.Tk()
    app = EmailApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
