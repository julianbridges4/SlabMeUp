"""
Test script for improved card detection
Creates a test card image and verifies detection works
"""

import cv2
import numpy as np
import requests
import io
from PIL import Image

def create_test_card_image():
    """Create a synthetic trading card image for testing"""
    # Create a white background
    img = np.ones((600, 400, 3), dtype=np.uint8) * 200
    
    # Draw a card boundary (2.5" x 3.5" ratio = 400x600 pixels)
    # Card area in center with slight rotation
    card_left = 50
    card_top = 50
    card_width = 300
    card_height = 450
    
    # Draw card rectangle
    cv2.rectangle(img, (card_left, card_top), (card_left + card_width, card_top + card_height), (100, 100, 150), 3)
    
    # Add some texture to the card
    card_region = img[card_top:card_top+card_height, card_left:card_left+card_width]
    noise = np.random.normal(0, 10, card_region.shape).astype(np.uint8)
    card_region = cv2.add(card_region, noise)
    img[card_top:card_top+card_height, card_left:card_left+card_width] = card_region
    
    # Add some details (like text or image on card)
    cv2.putText(img, "TEST CARD", (card_left + 80, card_top + 50), 
                cv2.FONT_HERSHEY_SIMPLEX, 1, (50, 50, 50), 2)
    cv2.circle(img, (card_left + 150, card_top + 200), 30, (100, 200, 100), -1)
    
    return img

def save_test_image(image_array, filename):
    """Save test image to file"""
    pil_img = Image.fromarray(image_array)
    pil_img.save(filename)
    print(f"✓ Created test image: {filename}")
    return filename

def test_debug_detection(image_path, backend_url="http://localhost:8000"):
    """Test the debug detection endpoint"""
    print(f"\n[TEST] Testing debug detection endpoint...")
    print(f"[TEST] Backend URL: {backend_url}")
    print(f"[TEST] Image path: {image_path}")
    
    try:
        with open(image_path, 'rb') as f:
            files = {'file': f}
            response = requests.post(
                f"{backend_url}/api/debug-detect-card",
                files=files,
                timeout=10
            )
        
        print(f"[TEST] Status code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"[TEST] Response received successfully")
            print(f"[TEST] Detection result:")
            print(f"  - Success: {data.get('success')}")
            print(f"  - Detected: {data['debug_info'].get('detected')}")
            print(f"  - Confidence: {data['debug_info'].get('confidence'):.2f}")
            print(f"  - Quality Score: {data['debug_info'].get('quality_score'):.2f}")
            print(f"  - Boundaries: {data['debug_info'].get('boundaries')}")
            print(f"  - Tilt Angle: {data['debug_info'].get('tilt_angle'):.1f}°")
            
            if data['debug_info'].get('detected'):
                print("\n✓ CARD DETECTED!")
                return True
            else:
                print("\n✗ Card not detected")
                return False
        else:
            print(f"[TEST] Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"[TEST] Exception: {str(e)}")
        return False

def test_real_analysis(image_path, backend_url="http://localhost:8000"):
    """Test the real batch-analyze endpoint"""
    print(f"\n[TEST] Testing real batch analysis endpoint...")
    
    try:
        with open(image_path, 'rb') as f:
            files = {'file': f}
            response = requests.post(
                f"{backend_url}/api/batch-analyze",
                files=files,
                timeout=30
            )
        
        print(f"[TEST] Status code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"[TEST] Response received successfully")
            
            if data.get('success'):
                print(f"✓ ANALYSIS SUCCESSFUL!")
                print(f"  - Grade: {data['psa_grade'].get('grade')} ({data['psa_grade'].get('grade_label')})")
                print(f"  - Confidence: {data['psa_grade'].get('confidence'):.0%}")
                return True
            else:
                print(f"✗ Analysis failed: {data.get('error')}")
                return False
        else:
            print(f"[TEST] Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"[TEST] Exception: {str(e)}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("Card Detection Test Suite")
    print("=" * 60)
    
    # Create test image
    test_img = create_test_card_image()
    test_path = "test_card.jpg"
    save_test_image(test_img, test_path)
    
    # Test debug endpoint
    debug_result = test_debug_detection(test_path)
    
    # If debug passed, test full analysis
    if debug_result:
        analysis_result = test_real_analysis(test_path)
    else:
        print("\n[TEST] Skipping full analysis since detection failed")
        analysis_result = False
    
    print("\n" + "=" * 60)
    print("Test Summary:")
    print(f"  - Debug Detection: {'✓ PASSED' if debug_result else '✗ FAILED'}")
    print(f"  - Full Analysis: {'✓ PASSED' if analysis_result else '✗ FAILED'}")
    print("=" * 60)
