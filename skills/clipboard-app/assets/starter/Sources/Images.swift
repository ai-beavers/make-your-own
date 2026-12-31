import AppKit
import ImageIO
import UniformTypeIdentifiers

/// One PNG and one small thumbnail, made once at capture. Lists only ever load the thumbnail.
struct PreparedImage {
    let png: Data, thumbnail: Data, hash: String, title: String

    /// Slow for large images, so call it off the main thread. Returns nil if it is no image or over the limit.
    init?(_ data: Data, maxBytes: Int) {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let info = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
              let width = info[kCGImagePropertyPixelWidth] as? Int,
              let height = info[kCGImagePropertyPixelHeight] as? Int else { return nil }
        if CGImageSourceGetType(source) as String? == UTType.png.identifier {
            png = data
        } else {
            guard let full = CGImageSourceCreateImageAtIndex(source, 0, nil), let made = Self.png(full) else { return nil }
            png = made
        }
        let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                                        kCGImageSourceCreateThumbnailWithTransform: true,
                                        kCGImageSourceThumbnailMaxPixelSize: 320]
        guard png.count <= maxBytes, let small = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary),
              let smallPNG = Self.png(small) else { return nil }
        thumbnail = smallPNG
        hash = Store.hash(png)
        title = "\(width) × \(height)"
    }

    static func png(_ image: CGImage) -> Data? {
        let out = NSMutableData()
        guard let d = CGImageDestinationCreateWithData(out, UTType.png.identifier as CFString, 1, nil) else { return nil }
        CGImageDestinationAddImage(d, image, nil)
        return CGImageDestinationFinalize(d) ? out as Data : nil
    }
}
