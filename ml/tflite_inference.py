"""
TensorFlow Lite Interpreter Service
On-device model inference for card detection
"""

import base64
from typing import Dict, Any, Optional, Tuple


class TFLiteInferenceService:
    """
    Wrapper for TensorFlow Lite inference
    This would be integrated with:
    - TensorFlow Lite iOS: CoreML runtime
    - TensorFlow Lite Android: TFLite Interpreter
    """
    
    def __init__(self, model_path: str):
        """
        Initialize TFLite interpreter
        
        Args:
            model_path: Path to .tflite model file
        """
        self.model_path = model_path
        self.interpreter = None
        self._initialize_interpreter()
    
    def _initialize_interpreter(self):
        """Initialize TFLite interpreter"""
        try:
            import tensorflow as tf
            
            # Load model
            self.interpreter = tf.lite.Interpreter(model_path=self.model_path)
            self.interpreter.allocate_tensors()
            
            # Get input/output details
            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
            
        except ImportError:
            # TensorFlow not available - would use native implementation
            pass
    
    def preprocess_image(self, image_data: bytes) -> Tuple[Any, Tuple[int, int]]:
        """
        Preprocess image for inference
        
        Args:
            image_data: Raw image bytes
            
        Returns:
            (preprocessed_array, original_size)
        """
        import numpy as np
        from PIL import Image
        import io
        
        # Load image
        image = Image.open(io.BytesIO(image_data))
        original_size = image.size
        
        # Resize to model input size (256x256)
        image = image.resize((256, 256), Image.Resampling.LANCZOS)
        
        # Convert to array
        img_array = np.array(image, dtype=np.float32)
        
        # Normalize
        img_array = img_array / 255.0
        
        # Add batch dimension
        img_array = np.expand_dims(img_array, axis=0)
        
        return img_array, original_size
    
    def detect_card(self, image_data: bytes) -> Dict[str, Any]:
        """
        Run card detection on device
        
        Args:
            image_data: Raw image bytes
            
        Returns:
            Detection results with bounding box and confidence
        """
        import numpy as np
        
        # Preprocess
        preprocessed, original_size = self.preprocess_image(image_data)
        
        if self.interpreter is None:
            # Return mock result for demo
            return self._get_mock_result(original_size)
        
        # Run inference
        self.interpreter.set_tensor(self.input_details[0]['index'], preprocessed)
        self.interpreter.invoke()
        
        # Get outputs
        bbox_output = self.interpreter.get_tensor(self.output_details[0]['index'])
        quality_output = self.interpreter.get_tensor(self.output_details[1]['index'])
        
        # Parse results
        bbox = bbox_output[0]
        quality = float(quality_output[0][0])
        
        # Scale bounding box to original size
        x = int(bbox[0] * original_size[0])
        y = int(bbox[1] * original_size[1])
        w = int(bbox[2] * original_size[0])
        h = int(bbox[3] * original_size[1])
        confidence = float(bbox[4])
        
        return {
            "detected": confidence > 0.5,
            "boundaries": {
                "x": x,
                "y": y,
                "width": w,
                "height": h,
            },
            "confidence": min(1.0, confidence),
            "quality_score": min(1.0, quality),
            "is_on_device": True,
        }
    
    def _get_mock_result(self, image_size: Tuple[int, int]) -> Dict[str, Any]:
        """Return mock result when TensorFlow not available"""
        return {
            "detected": True,
            "boundaries": {
                "x": int(image_size[0] * 0.1),
                "y": int(image_size[1] * 0.1),
                "width": int(image_size[0] * 0.8),
                "height": int(image_size[1] * 0.8),
            },
            "confidence": 0.8,
            "quality_score": 0.75,
            "is_on_device": False,
            "note": "Mock result - TensorFlow not available",
        }
