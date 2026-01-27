"""
Android Native Module for TensorFlow Lite Integration
To be integrated with React Native bridge
"""

java_code = """
package com.slabmeup.ml;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;

import com.facebook.react.bridge.Promise;
import com.facebook.react.bridge.ReactApplicationContext;
import com.facebook.react.bridge.ReactContextBaseJavaModule;
import com.facebook.react.bridge.ReactMethod;
import com.facebook.react.bridge.WritableMap;
import com.facebook.react.bridge.WritableNativeMap;

import org.tensorflow.lite.Interpreter;
import org.tensorflow.lite.support.image.TensorImage;
import org.tensorflow.lite.support.image.ops.NormalizeOp;
import org.tensorflow.lite.support.image.ops.ResizeOp;
import org.tensorflow.lite.support.image.processor.ImageProcessor;

import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.io.FileInputStream;

public class CardDetectionModule extends ReactContextBaseJavaModule {
    private Interpreter tfliteInterpreter;
    private ImageProcessor imageProcessor;
    
    public CardDetectionModule(ReactApplicationContext context) {
        super(context);
        initializeTFLite();
    }
    
    @Override
    public String getName() {
        return "CardDetection";
    }
    
    private void initializeTFLite() {
        try {
            // Load TFLite model
            tfliteInterpreter = new Interpreter(
                loadModelFile("card_detection.tflite")
            );
            
            // Setup image processor
            imageProcessor = new ImageProcessor.Builder()
                .add(new ResizeOp(256, 256, ResizeOp.ResizeMethod.BILINEAR))
                .add(new NormalizeOp(127.5f, 127.5f))
                .build();
                
        } catch (IOException e) {
            e.printStackTrace();
        }
    }
    
    @ReactMethod
    public void detectCard(String imagePath, Promise promise) {
        try {
            // Load image
            Bitmap bitmap = BitmapFactory.decodeFile(imagePath);
            
            // Create TensorImage
            TensorImage tensorImage = new TensorImage(org.tensorflow.lite.DataType.UINT8);
            tensorImage.load(bitmap);
            
            // Process image
            tensorImage = imageProcessor.process(tensorImage);
            
            // Run inference
            float[][] outputBbox = new float[1][5];
            float[][] outputQuality = new float[1][1];
            
            Object[] inputs = {tensorImage.getBuffer()};
            Object[] outputs = {outputBbox, outputQuality};
            
            tfliteInterpreter.runForMultipleInputsOutputs(inputs, outputs);
            
            // Parse results
            WritableMap result = new WritableNativeMap();
            result.putBoolean("detected", outputBbox[0][4] > 0.5f);
            result.putDouble("confidence", outputBbox[0][4]);
            result.putDouble("quality_score", outputQuality[0][0]);
            
            WritableMap boundaries = new WritableNativeMap();
            boundaries.putInt("x", (int)(outputBbox[0][0] * bitmap.getWidth()));
            boundaries.putInt("y", (int)(outputBbox[0][1] * bitmap.getHeight()));
            boundaries.putInt("width", (int)(outputBbox[0][2] * bitmap.getWidth()));
            boundaries.putInt("height", (int)(outputBbox[0][3] * bitmap.getHeight()));
            result.putMap("boundaries", boundaries);
            
            result.putBoolean("is_on_device", true);
            
            promise.resolve(result);
            
        } catch (Exception e) {
            promise.reject("Detection Error", e.getMessage());
        }
    }
    
    private MappedByteBuffer loadModelFile(String modelName) throws IOException {
        FileInputStream fileInputStream = new FileInputStream(
            getReactApplicationContext().getFilesDir() + "/" + modelName
        );
        FileChannel fileChannel = fileInputStream.getChannel();
        long startOffset = 0;
        long declaredLength = fileChannel.size();
        return fileChannel.map(FileChannel.MapMode.READ_ONLY, startOffset, declaredLength);
    }
    
    @Override
    public void onCatalystInstanceDestroy() {
        if (tfliteInterpreter != null) {
            tfliteInterpreter.close();
        }
    }
}
"""

print(java_code)
