#!/usr/bin/env python3
"""
PyInstaller Label Studio Launcher
Starts Label Studio frontend and ML backend as threads
"""

import sys
import time
import signal
import atexit
import threading
from pathlib import Path


class LabelStudioLauncher:
    def __init__(self):
        self.frontend_thread = None
        self.backend_thread = None
        self.threads = []
        self.shutdown_event = threading.Event()

    def cleanup(self):
        """Clean up all threads"""
        print("Cleaning up threads...")
        self.shutdown_event.set()

        # Wait for threads to finish
        for thread in self.threads:
            try:
                if thread.is_alive():
                    thread.join(timeout=5)
            except Exception as e:
                print(f"Error cleaning up thread: {e}")

    def run_frontend(self):
        """Run Label Studio frontend in thread"""
        try:
            print("Starting Label Studio frontend...")

            # Import and run Label Studio server directly
            from label_studio.core.wsgi import application
            from django.core.management import execute_from_command_line
            import os

            # Set environment variables for Label Studio
            os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'label_studio.core.settings.label_studio')
            os.environ.setdefault('LABEL_STUDIO_HOST', '0.0.0.0')
            os.environ.setdefault('LABEL_STUDIO_PORT', '8080')

            # Run the server
            sys.argv = ['manage.py', 'runserver', '0.0.0.0:8080', '--noreload']

            print("Frontend started successfully")
            execute_from_command_line(sys.argv)

        except Exception as e:
            print(f"Failed to start frontend: {e}")
            self.shutdown_event.set()

    def run_backend(self):
        """Run Label Studio ML backend in thread"""
        try:
            print("Starting Label Studio ML backend...")

            # Try to import and run ML backend
            try:
                import label_studio_ml
                from label_studio_ml.server import app
                import uvicorn

                print("Backend started successfully")
                uvicorn.run(app, host="0.0.0.0", port=9090, log_level="info")

            except ImportError:
                print("label-studio-ml not available, skipping ML backend...")
                return

        except Exception as e:
            print(f"Failed to start backend: {e}")
            print("Continuing without ML backend...")

    def start_frontend(self):
        """Start Label Studio frontend thread"""
        try:
            self.frontend_thread = threading.Thread(target=self.run_frontend, daemon=True)
            self.threads.append(self.frontend_thread)
            self.frontend_thread.start()
            print(f"Frontend thread started")
            return True
        except Exception as e:
            print(f"Failed to start frontend thread: {e}")
            return False

    def start_backend(self):
        """Start Label Studio ML backend thread"""
        try:
            self.backend_thread = threading.Thread(target=self.run_backend, daemon=True)
            self.threads.append(self.backend_thread)
            self.backend_thread.start()
            print(f"Backend thread started")
            return True
        except Exception as e:
            print(f"Failed to start backend thread: {e}")
            print("Continuing without ML backend...")
            return True  # Don't fail the entire application

    def monitor_threads(self):
        """Monitor threads and restart if needed"""
        while not self.shutdown_event.is_set():
            try:
                # Check frontend
                if self.frontend_thread and not self.frontend_thread.is_alive():
                    print("Frontend thread died, restarting...")
                    self.start_frontend()

                # Check backend
                if self.backend_thread and not self.backend_thread.is_alive():
                    print("Backend thread died, restarting...")
                    self.start_backend()

                time.sleep(5)  # Check every 5 seconds

            except Exception as e:
                print(f"Error in thread monitoring: {e}")
                time.sleep(5)

    def run(self):
        """Main execution function"""
        # Register cleanup function
        atexit.register(self.cleanup)

        # Handle signals
        signal.signal(signal.SIGINT, lambda s, f: (self.cleanup(), sys.exit(0)))
        signal.signal(signal.SIGTERM, lambda s, f: (self.cleanup(), sys.exit(0)))

        print("PyInstaller Label Studio Launcher")
        print("=" * 40)

        # Start services
        if not self.start_backend():
            print("Failed to start ML backend. Exiting.")
            sys.exit(1)

        # Wait a moment for backend to initialize
        time.sleep(3)

        if not self.start_frontend():
            print("Failed to start frontend. Exiting.")
            sys.exit(1)

        print("\nLabel Studio is starting up...")
        print("Frontend will be available at: http://localhost:8080")
        print("ML Backend will be available at: http://localhost:9090")
        print("\nPress Ctrl+C to stop all services")

        # Start monitoring in a separate thread
        monitor_thread = threading.Thread(target=self.monitor_threads, daemon=True)
        monitor_thread.start()

        try:
            # Keep main thread alive
            while not self.shutdown_event.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutdown requested...")
            self.cleanup()
            sys.exit(0)


def main():
    launcher = LabelStudioLauncher()
    launcher.run()


if __name__ == "__main__":
    main()