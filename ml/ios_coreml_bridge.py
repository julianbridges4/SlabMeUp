"""
iOS Native Module for CoreML Integration
To be integrated with React Native bridge
"""

# This is TypeScript/Objective-C bridge code
# Place in: ios/SlabMeUp/CoreMLBridge.swift

swift_code = """
import CoreML
import Vision
import UIKit

@objc(CardDetectionBridge)
class CardDetectionBridge: NSObject {
    
    static let shared = CardDetectionBridge()
    var model: CardDetection?
    
    override init() {
        super.init()
        loadModel()
    }
    
    private func loadModel() {
        do {
            self.model = try CardDetection(configuration: MLModelConfiguration())
        } catch {
            print("Failed to load CoreML model: \\(error)")
        }
    }
    
    @objc func detectCard(_ imagePath: String, 
                         resolver: @escaping RCTPromiseResolveBlock,
                         rejecter: @escaping RCTPromiseRejectBlock) {
        
        DispatchQueue.global().async {
            do {
                // Load image
                guard let image = UIImage(contentsOfFile: imagePath) else {
                    throw NSError(domain: "Image", code: 1, userInfo: nil)
                }
                
                // Convert to pixel buffer
                guard let pixelBuffer = self.imageToPixelBuffer(image) else {
                    throw NSError(domain: "Conversion", code: 2, userInfo: nil)
                }
                
                // Run inference
                guard let model = self.model else {
                    throw NSError(domain: "Model", code: 3, userInfo: nil)
                }
                
                let input = CardDetectionInput(imageAt: pixelBuffer)
                let output = try model.prediction(input: input)
                
                // Parse results
                let result: [String: Any] = [
                    "detected": true,
                    "confidence": output.confidence,
                    "boundaries": [
                        "x": output.x.floatValue,
                        "y": output.y.floatValue,
                        "width": output.width.floatValue,
                        "height": output.height.floatValue,
                    ],
                    "quality_score": output.quality,
                    "is_on_device": true,
                ]
                
                DispatchQueue.main.async {
                    resolver(result)
                }
            } catch {
                rejecter("detection_error", error.localizedDescription, error)
            }
        }
    }
    
    private func imageToPixelBuffer(_ image: UIImage) -> CVPixelBuffer? {
        let attrs = [
            kCVPixelBufferCGImageCompatibilityKey: kCFBooleanTrue,
            kCVPixelBufferCGBitmapContextCompatibilityKey: kCFBooleanTrue
        ] as CFDictionary
        
        var pixelBuffer: CVPixelBuffer?
        let status = CVPixelBufferCreate(
            kCFAllocatorDefault,
            Int(image.size.width),
            Int(image.size.height),
            kCVPixelFormatType_32ARGB,
            attrs,
            &pixelBuffer
        )
        
        guard status == kCVReturnSuccess else { return nil }
        
        CVPixelBufferLockBaseAddress(pixelBuffer!, .readAndWrite)
        defer { CVPixelBufferUnlockBaseAddress(pixelBuffer!, .readAndWrite) }
        
        let pixelData = CVPixelBufferGetBaseAddress(pixelBuffer!)
        let colorSpace = CGColorSpaceCreateDeviceRGB()
        let context = CGContext(
            data: pixelData,
            width: Int(image.size.width),
            height: Int(image.size.height),
            bitsPerComponent: 8,
            bytesPerRow: CVPixelBufferGetBytesPerRow(pixelBuffer!),
            space: colorSpace,
            bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue
        )
        
        context?.draw(image.cgImage!, in: CGRect(origin: .zero, size: image.size))
        
        return pixelBuffer
    }
}
"""

print(swift_code)
