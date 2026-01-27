"""
TensorFlow Lite model for on-device card detection
Generated for iOS (CoreML) and Android (TensorFlow Lite)
"""

import numpy as np
import tensorflow as tf
from typing import Tuple, Dict, Any


def create_card_detection_model() -> tf.keras.Model:
    """
    Create a lightweight TensorFlow Lite model for card detection
    Optimized for mobile devices
    """
    
    # Input layer
    inputs = tf.keras.Input(shape=(256, 256, 3), name="input_image")
    
    # Lightweight architecture (MobileNetV2-like)
    x = tf.keras.layers.Conv2D(32, (3, 3), strides=(2, 2), padding="same", activation="relu")(inputs)
    x = tf.keras.layers.BatchNormalization()(x)
    
    x = tf.keras.layers.DepthwiseConv2D((3, 3), padding="same", activation="relu")(x)
    x = tf.keras.layers.BatchNormalization()(x)
    x = tf.keras.layers.Conv2D(64, (1, 1), activation="relu")(x)
    x = tf.keras.layers.BatchNormalization()(x)
    
    x = tf.keras.layers.Conv2D(64, (3, 3), strides=(2, 2), padding="same", activation="relu")(x)
    x = tf.keras.layers.BatchNormalization()(x)
    
    x = tf.keras.layers.DepthwiseConv2D((3, 3), padding="same", activation="relu")(x)
    x = tf.keras.layers.BatchNormalization()(x)
    x = tf.keras.layers.Conv2D(128, (1, 1), activation="relu")(x)
    x = tf.keras.layers.BatchNormalization()(x)
    
    # Global average pooling
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    
    # Dense layers
    x = tf.keras.layers.Dense(128, activation="relu")(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    
    # Output layers
    # Card detection: [x, y, width, height, confidence]
    bbox_output = tf.keras.layers.Dense(5, name="bbox_output")(x)
    
    # Quality score: [0-1]
    quality_output = tf.keras.layers.Dense(1, activation="sigmoid", name="quality_output")(x)
    
    # Model
    model = tf.keras.Model(inputs=inputs, outputs=[bbox_output, quality_output])
    
    return model


def convert_to_tflite(model: tf.keras.Model, output_path: str) -> None:
    """
    Convert Keras model to TensorFlow Lite format
    """
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    
    # Enable quantization
    converter.target_spec.supported_ops = [
        tf.lite.OpsSet.TFLITE_BUILTINS,
    ]
    
    tflite_model = converter.convert()
    
    with open(output_path, 'wb') as f:
        f.write(tflite_model)
    
    print(f"TFLite model saved to {output_path}")


def convert_to_coreml(model: tf.keras.Model, output_path: str) -> None:
    """
    Convert Keras model to CoreML format for iOS
    Requires: pip install coremltools
    """
    try:
        import coremltools as ct
        
        mlmodel = ct.convert(model)
        mlmodel.save(output_path)
        
        print(f"CoreML model saved to {output_path}")
    except ImportError:
        print("coremltools not installed. Install with: pip install coremltools")


if __name__ == "__main__":
    # Create and export models
    print("Creating card detection model...")
    model = create_card_detection_model()
    
    print("Converting to TensorFlow Lite...")
    convert_to_tflite(model, "models/card_detection.tflite")
    
    print("Converting to CoreML...")
    convert_to_coreml(model, "models/CardDetection.mlmodel")
    
    print("Done!")
