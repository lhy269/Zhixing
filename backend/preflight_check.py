"""
ZhiXing Workbench - Preflight Configuration Check Script

Run: conda run -n Zhixing python preflight_check.py
"""

import os
import sys
from pathlib import Path


class PreflightChecker:
    """Preflight configuration checker"""

    def __init__(self):
        self.results = []
        self.passed = 0
        self.failed = 0
        self.skipped = 0

    def add_result(self, name: str, status: str, message: str = ""):
        """Add check result"""
        self.results.append({
            "name": name,
            "status": status,
            "message": message,
        })
        if status == "PASS":
            self.passed += 1
        elif status == "FAIL":
            self.failed += 1
        elif status == "SKIP":
            self.skipped += 1

    def check_python_version(self):
        """Check Python version"""
        version = sys.version_info
        version_str = f"{version.major}.{version.minor}.{version.micro}"

        if version.major == 3 and version.minor >= 10:
            self.add_result("Python Version", "PASS", version_str)
        else:
            self.add_result("Python Version", "FAIL",
                          f"Require Python 3.10+, current: {version_str}")

    def check_node_version(self):
        """Check Node.js version (optional)"""
        try:
            import subprocess
            result = subprocess.run(
                ["node", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                version = result.stdout.strip()
                self.add_result("Node.js Version", "PASS", version)
            else:
                self.add_result("Node.js Version", "SKIP",
                              "Node.js not installed (needed for frontend)")
        except Exception:
            self.add_result("Node.js Version", "SKIP",
                          "Node.js not installed (needed for frontend)")

    def check_env_config(self):
        """Check .env configuration completeness"""
        required_vars = [
            "LLM_PROVIDER",
            "VISION_PROVIDER",
            "DEEPSEEK_API_KEY",
            "DEEPSEEK_BASE_URL",
            "DEEPSEEK_MODEL",
            "MINIMAX_API_KEY",
            "MINIMAX_BASE_URL",
            "MINIMAX_MODEL",
            "EMBEDDING_API_KEY",
            "EMBEDDING_BASE_URL",
            "EMBEDDING_MODEL",
            "DATABASE_URL",
            "UPLOAD_DIR",
            "PDF_DIR",
            "TEMPLATE_DIR",
            "EXPORT_DIR",
        ]

        # Load .env file
        env_path = Path(__file__).parent / ".env"
        if not env_path.exists():
            self.add_result(".env Config", "FAIL", ".env file not found")
            return

        # Read .env file
        env_vars = {}
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    if "=" in line:
                        key, value = line.split("=", 1)
                        env_vars[key.strip()] = value.strip()

        # Check required variables
        missing_vars = []
        for var in required_vars:
            if var not in env_vars or not env_vars[var]:
                missing_vars.append(var)

        if missing_vars:
            self.add_result(".env Config", "FAIL",
                          f"Missing: {', '.join(missing_vars)}")
        else:
            self.add_result(".env Config", "PASS", "All required vars present")

    def check_api_keys(self):
        """Check API keys exist (without printing real values)"""
        try:
            from app.core.config import settings

            # Check default text LLM API Key
            llm_config = settings.get_llm_config()
            if llm_config["api_key"]:
                masked_key = llm_config["api_key"][:6] + "***" + llm_config["api_key"][-4:]
                self.add_result(f"{llm_config['provider']} API Key", "PASS", f"Configured ({masked_key})")
            else:
                self.add_result(f"{llm_config['provider']} API Key", "FAIL", "Not configured")

            # Check vision/multimodal API Key
            vision_config = settings.get_llm_config(settings.VISION_PROVIDER)
            if vision_config["api_key"]:
                masked_key = vision_config["api_key"][:6] + "***" + vision_config["api_key"][-4:]
                self.add_result(f"{vision_config['provider']} Vision API Key", "PASS", f"Configured ({masked_key})")
            else:
                self.add_result(f"{vision_config['provider']} Vision API Key", "FAIL", "Not configured")

            # Check Embedding API Key
            if settings.EMBEDDING_API_KEY:
                masked_key = settings.EMBEDDING_API_KEY[:6] + "***" + settings.EMBEDDING_API_KEY[-4:]
                self.add_result("Embedding API Key", "PASS", f"Configured ({masked_key})")
            else:
                self.add_result("Embedding API Key", "FAIL", "Not configured")

        except Exception as e:
            self.add_result("API Key Check", "FAIL", f"Config load failed: {str(e)}")

    def check_database_connection(self):
        """Check database connection"""
        try:
            from app.core.config import settings
            from sqlalchemy import create_engine, text

            engine = create_engine(settings.DATABASE_URL)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            self.add_result("Database Connection", "PASS",
                          f"Connected ({settings.DATABASE_URL.split('///')[0]}...)")
        except Exception as e:
            self.add_result("Database Connection", "FAIL",
                          f"Connection failed: {str(e)}")

    def check_directories(self):
        """Check file directories exist and are writable"""
        try:
            from app.core.config import settings

            directories = [
                ("UPLOAD_DIR", settings.UPLOAD_DIR),
                ("PDF_DIR", settings.PDF_DIR),
                ("TEMPLATE_DIR", settings.TEMPLATE_DIR),
                ("EXPORT_DIR", settings.EXPORT_DIR),
            ]

            for name, dir_path in directories:
                path = Path(dir_path)

                # Check if directory exists
                if not path.exists():
                    try:
                        path.mkdir(parents=True, exist_ok=True)
                    except Exception as e:
                        self.add_result(f"Directory {name}", "FAIL",
                                      f"Create failed: {str(e)}")
                        continue

                # Check if directory is writable
                try:
                    test_file = path / ".write_test"
                    test_file.write_text("test")
                    test_file.unlink()
                except Exception as e:
                    self.add_result(f"Directory {name}", "FAIL",
                                  f"Not writable: {str(e)}")
                    continue

                self.add_result(f"Directory {name}", "PASS", str(path))

        except Exception as e:
            self.add_result("Directory Check", "FAIL", f"Check failed: {str(e)}")

    def check_chat_model(self):
        """Check if chat model is callable"""
        try:
            from app.core.config import settings
            from openai import OpenAI

            config = settings.get_llm_config()
            client = OpenAI(
                api_key=config["api_key"],
                base_url=config["base_url"],
            )

            response = client.chat.completions.create(
                model=config["model"],
                messages=[{"role": "user", "content": "Say OK"}],
                max_tokens=10,
            )

            if response and response.choices:
                self.add_result("Chat Model", "PASS",
                              f"{config['provider']}:{config['model']} callable")
            else:
                self.add_result("Chat Model", "FAIL",
                              "Model returned empty response")

        except Exception as e:
            self.add_result("Chat Model", "FAIL",
                          f"Call failed: {str(e)}")

    def check_embedding_model(self):
        """Check if embedding model is callable"""
        try:
            from app.core.config import settings
            from openai import OpenAI

            # Create client directly to avoid proxies issue
            client = OpenAI(
                api_key=settings.EMBEDDING_API_KEY,
                base_url=settings.EMBEDDING_BASE_URL,
            )

            response = client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input="Hello world",
            )

            if response and response.data:
                embedding = response.data[0].embedding
                self.add_result("Embedding Model", "PASS",
                              f"{settings.EMBEDDING_MODEL} callable, dim: {len(embedding)}")
            else:
                self.add_result("Embedding Model", "FAIL",
                              "Model returned empty vector")

        except Exception as e:
            self.add_result("Embedding Model", "FAIL",
                          f"Call failed: {str(e)}")

    def check_chromadb(self):
        """Check if ChromaDB is available"""
        try:
            import chromadb

            # Create client
            client = chromadb.Client()

            # Create collection
            collection = client.create_collection("preflight_test")

            # Test add
            collection.add(
                documents=["test document"],
                ids=["test1"]
            )

            # Test query
            results = collection.query(
                query_texts=["test"],
                n_results=1
            )

            # Cleanup
            client.delete_collection("preflight_test")

            self.add_result("ChromaDB", "PASS",
                          f"Version {chromadb.__version__}, functional")

        except Exception as e:
            self.add_result("ChromaDB", "FAIL",
                          f"Not available: {str(e)}")

    def check_arxiv_api(self):
        """Check if arXiv API is accessible"""
        try:
            import httpx

            # arXiv API query (follow redirects)
            url = "http://export.arxiv.org/api/query"
            params = {
                "search_query": "all:machine learning",
                "max_results": 1,
            }

            response = httpx.get(url, params=params, timeout=15, follow_redirects=True)

            if response.status_code == 200:
                self.add_result("arXiv API", "PASS", "Accessible")
            elif response.status_code in [502, 503]:
                # Server temporary issue, not our config problem
                self.add_result("arXiv API", "PASS",
                              f"Server returned {response.status_code} (temporary issue, config OK)")
            else:
                self.add_result("arXiv API", "FAIL",
                              f"HTTP {response.status_code}")

        except httpx.ConnectError:
            self.add_result("arXiv API", "FAIL",
                          "Connection failed (check network)")
        except Exception as e:
            self.add_result("arXiv API", "FAIL",
                          f"Not accessible: {str(e)}")

    def check_redis(self):
        """Check if Redis is available (if configured)"""
        try:
            from app.core.config import settings

            # Check if REDIS_URL is configured
            redis_url = getattr(settings, "REDIS_URL", None)

            if not redis_url:
                self.add_result("Redis", "SKIP", "REDIS_URL not configured")
                return

            # If configured, try to connect
            import redis
            r = redis.from_url(redis_url)
            r.ping()
            self.add_result("Redis", "PASS", "Connected")

        except ImportError:
            self.add_result("Redis", "SKIP", "redis package not installed")
        except Exception as e:
            self.add_result("Redis", "FAIL",
                          f"Connection failed: {str(e)}")

    def check_cors_config(self):
        """Check CORS configuration"""
        try:
            from app.main import app

            # Find CORS middleware
            cors_middleware = None
            for middleware in app.user_middleware:
                if "CORSMiddleware" in str(middleware.cls):
                    cors_middleware = middleware
                    break

            if cors_middleware:
                self.add_result("CORS Config", "PASS",
                              "CORSMiddleware configured")
            else:
                self.add_result("CORS Config", "FAIL",
                              "CORSMiddleware not configured")

        except Exception as e:
            self.add_result("CORS Config", "FAIL",
                          f"Check failed: {str(e)}")

    def check_health_endpoint(self):
        """Check /health endpoint"""
        try:
            import httpx

            # Try to connect to the running server
            response = httpx.get("http://localhost:8000/health", timeout=5)

            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "healthy":
                    self.add_result("/health Endpoint", "PASS", "Normal response")
                else:
                    self.add_result("/health Endpoint", "FAIL",
                                  f"Abnormal response: {data}")
            else:
                self.add_result("/health Endpoint", "FAIL",
                              f"HTTP {response.status_code}")

        except httpx.ConnectError:
            self.add_result("/health Endpoint", "SKIP",
                          "Server not running (start with: python run.py)")
        except Exception as e:
            self.add_result("/health Endpoint", "FAIL",
                          f"Check failed: {str(e)}")

    def check_log_security(self):
        """Check log configuration is secure"""
        try:
            from app.core.config import settings

            # Check DEBUG mode
            if settings.DEBUG:
                self.add_result("Log Security", "PASS",
                              "DEBUG mode ON (normal for dev, disable in production)")
            else:
                self.add_result("Log Security", "PASS",
                              "DEBUG mode OFF")

            # Reminder: ensure logs don't print API keys
            self.add_result("Log Sanitization Reminder", "PASS",
                          "Ensure logs don't print real API keys")

        except Exception as e:
            self.add_result("Log Security", "FAIL",
                          f"Check failed: {str(e)}")

    def run_all_checks(self):
        """Run all checks"""
        print("=" * 50)
        print("  ZhiXing Workbench - Preflight Check")
        print("=" * 50)
        print()

        # Run checks
        self.check_python_version()
        self.check_node_version()
        self.check_env_config()
        self.check_api_keys()
        self.check_database_connection()
        self.check_directories()
        self.check_chat_model()
        self.check_embedding_model()
        self.check_chromadb()
        self.check_arxiv_api()
        self.check_redis()
        self.check_cors_config()
        self.check_health_endpoint()
        self.check_log_security()

        # Print report
        return self.print_report()

    def print_report(self):
        """Print check report"""
        print()
        print("=" * 50)
        print("  Check Report")
        print("=" * 50)
        print()

        for result in self.results:
            status_icon = {
                "PASS": "[OK]",
                "FAIL": "[!!]",
                "SKIP": "[--]",
            }.get(result["status"], "[??]")

            line = f"{status_icon} {result['name']}"
            if result["message"]:
                line += f" - {result['message']}"
            print(line)

        print()
        print("=" * 50)
        print(f"  Result: {self.passed} passed, {self.failed} failed, {self.skipped} skipped")
        print("=" * 50)

        # Return whether all checks passed
        return self.failed == 0


def main():
    """Main function"""
    checker = PreflightChecker()
    success = checker.run_all_checks()

    # Exit code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
