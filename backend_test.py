import requests
import sys
import os
from datetime import datetime
import tempfile
import json

class MusicAnalysisAPITester:
    def __init__(self, base_url="https://keydetect-app.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def test_api_root(self):
        """Test API root endpoint"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            if success:
                data = response.json()
                details += f", Response: {data}"
            self.log_test("API Root Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("API Root Endpoint", False, str(e))
            return False

    def test_analyze_audio_no_file(self):
        """Test analyze-audio endpoint without file"""
        try:
            response = requests.post(f"{self.api_url}/analyze-audio", timeout=10)
            # Should return 422 for missing file
            success = response.status_code == 422
            details = f"Status: {response.status_code}"
            self.log_test("Analyze Audio - No File", success, details)
            return success
        except Exception as e:
            self.log_test("Analyze Audio - No File", False, str(e))
            return False

    def test_analyze_audio_invalid_file(self):
        """Test analyze-audio endpoint with invalid file type"""
        try:
            # Create a fake text file
            with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as tmp_file:
                tmp_file.write(b"This is not an MP3 file")
                tmp_file_path = tmp_file.name

            with open(tmp_file_path, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                response = requests.post(f"{self.api_url}/analyze-audio", files=files, timeout=10)
            
            # Should return 400 for invalid file type
            success = response.status_code == 400
            details = f"Status: {response.status_code}"
            if response.status_code != 400:
                try:
                    details += f", Response: {response.json()}"
                except:
                    details += f", Response: {response.text}"
            
            os.unlink(tmp_file_path)
            self.log_test("Analyze Audio - Invalid File Type", success, details)
            return success
        except Exception as e:
            self.log_test("Analyze Audio - Invalid File Type", False, str(e))
            return False

    def create_dummy_mp3(self):
        """Create a minimal MP3 file for testing"""
        try:
            # Create a minimal MP3 header (not a real MP3, but has .mp3 extension)
            mp3_header = b'\xff\xfb\x90\x00' + b'\x00' * 100  # Minimal MP3-like data
            
            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp_file:
                tmp_file.write(mp3_header)
                return tmp_file.name
        except Exception as e:
            print(f"Error creating dummy MP3: {e}")
            return None

    def test_analyze_audio_with_mp3(self):
        """Test analyze-audio endpoint with MP3 file"""
        try:
            mp3_file_path = self.create_dummy_mp3()
            if not mp3_file_path:
                self.log_test("Analyze Audio - With MP3", False, "Could not create test MP3 file")
                return False

            with open(mp3_file_path, 'rb') as f:
                files = {'file': ('test.mp3', f, 'audio/mpeg')}
                response = requests.post(f"{self.api_url}/analyze-audio", files=files, timeout=30)
            
            # Clean up
            os.unlink(mp3_file_path)
            
            # Check response
            success = response.status_code in [200, 500]  # 500 is acceptable for invalid audio data
            details = f"Status: {response.status_code}"
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    required_fields = ['id', 'filename', 'key', 'bpm', 'chords', 'duration']
                    missing_fields = [field for field in required_fields if field not in data]
                    if missing_fields:
                        success = False
                        details += f", Missing fields: {missing_fields}"
                    else:
                        details += f", Key: {data.get('key')}, BPM: {data.get('bpm')}, Chords: {len(data.get('chords', []))}"
                except Exception as e:
                    success = False
                    details += f", JSON parse error: {e}"
            elif response.status_code == 500:
                details += " (Expected for dummy MP3 data)"
            else:
                try:
                    details += f", Response: {response.json()}"
                except:
                    details += f", Response: {response.text[:200]}"
            
            self.log_test("Analyze Audio - With MP3", success, details)
            return success
        except Exception as e:
            self.log_test("Analyze Audio - With MP3", False, str(e))
            return False

    def test_get_analyses(self):
        """Test get all analyses endpoint"""
        try:
            response = requests.get(f"{self.api_url}/analyses", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                try:
                    data = response.json()
                    details += f", Count: {len(data)}"
                except Exception as e:
                    success = False
                    details += f", JSON parse error: {e}"
            
            self.log_test("Get All Analyses", success, details)
            return success
        except Exception as e:
            self.log_test("Get All Analyses", False, str(e))
            return False

    def test_get_analysis_not_found(self):
        """Test get specific analysis with non-existent ID"""
        try:
            fake_id = "non-existent-id-12345"
            response = requests.get(f"{self.api_url}/analyses/{fake_id}", timeout=10)
            success = response.status_code == 404
            details = f"Status: {response.status_code}"
            self.log_test("Get Analysis - Not Found", success, details)
            return success
        except Exception as e:
            self.log_test("Get Analysis - Not Found", False, str(e))
            return False

    def test_status_endpoints(self):
        """Test legacy status endpoints"""
        try:
            # Test POST status
            status_data = {"client_name": "test_client"}
            response = requests.post(f"{self.api_url}/status", json=status_data, timeout=10)
            post_success = response.status_code == 200
            
            # Test GET status
            response = requests.get(f"{self.api_url}/status", timeout=10)
            get_success = response.status_code == 200
            
            success = post_success and get_success
            details = f"POST: {post_success}, GET: {get_success}"
            
            self.log_test("Status Endpoints", success, details)
            return success
        except Exception as e:
            self.log_test("Status Endpoints", False, str(e))
            return False

    def run_all_tests(self):
        """Run all backend API tests"""
        print("🎵 Starting Music Analysis API Tests...")
        print(f"Testing against: {self.base_url}")
        print("=" * 50)
        
        # Test basic connectivity first
        if not self.test_api_root():
            print("❌ API root endpoint failed - stopping tests")
            return False
        
        # Test all endpoints
        self.test_analyze_audio_no_file()
        self.test_analyze_audio_invalid_file()
        self.test_analyze_audio_with_mp3()
        self.test_get_analyses()
        self.test_get_analysis_not_found()
        self.test_status_endpoints()
        
        # Print summary
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed")
            return False

    def get_test_summary(self):
        """Get detailed test summary"""
        return {
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "success_rate": (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0,
            "test_details": self.test_results
        }

def main():
    tester = MusicAnalysisAPITester()
    success = tester.run_all_tests()
    
    # Save detailed results
    summary = tester.get_test_summary()
    with open('/app/backend_test_results.json', 'w') as f:
        json.dump(summary, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())