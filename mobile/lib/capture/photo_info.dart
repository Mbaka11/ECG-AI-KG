import 'dart:typed_data';
import 'dart:ui';

import 'page_quad.dart';

/// Size in pixels of a JPEG or PNG once it is upright, from the file header.
///
/// The contract counts corners in the pixels of the upright photo. Phones often store the
/// picture lying on its side with an EXIF flag, and the app shows a reduced copy, so neither the
/// stored size nor the size on the screen can be used. Null when the file is not a JPEG or PNG.
Size? uprightPhotoSize(Uint8List b) {
  try {
    final d = ByteData.sublistView(b);
    if (d.getUint32(0) == 0x89504E47) return _size(d.getUint32(16), d.getUint32(20), 1);
    if (d.getUint16(0) != 0xFFD8) return null;
    var turned = 1;
    for (var i = 2;;) {
      if (b[i] != 0xFF) return null;
      final marker = b[i + 1];
      if (marker == 0xFF) {
        i++; // padding
        continue;
      }
      final length = d.getUint16(i + 2);
      final isFrame = marker >= 0xC0 && marker <= 0xCF && !const {0xC4, 0xC8, 0xCC}.contains(marker);
      if (isFrame) return _size(d.getUint16(i + 7), d.getUint16(i + 5), turned);
      if (marker == 0xDA || marker == 0xD9) return null;
      if (marker == 0xE1 && turned == 1) turned = _orientation(ByteData.sublistView(b, i + 4, i + 2 + length)) ?? 1;
      i += 2 + length;
    }
  } on RangeError {
    return null;
  }
}

Size? _size(int w, int h, int orientation) =>
    w == 0 || h == 0 ? null : (orientation >= 5 ? Size(h.toDouble(), w.toDouble()) : Size(w.toDouble(), h.toDouble()));

/// EXIF tag 0x0112 of the main image; null when this block has none.
int? _orientation(ByteData d) {
  try {
    if (d.getUint32(0) != 0x45786966) return null; // "Exif"
    const tiff = 6;
    final e = d.getUint16(tiff) == 0x4949 ? Endian.little : Endian.big;
    final ifd = tiff + d.getUint32(tiff + 4, e);
    for (var k = 0; k < d.getUint16(ifd, e); k++) {
      final at = ifd + 2 + 12 * k;
      if (d.getUint16(at, e) == 0x0112) {
        final v = d.getUint16(at + 8, e);
        return v >= 1 && v <= 8 ? v : null;
      }
    }
  } on RangeError {
    // Damaged EXIF: the photo is taken as it is stored, like the server does.
  }
  return null;
}

/// Fractions of the photo (screen) to pixels of the upright photo (server), and back.
List<(double, double)> quadToPixels(PageQuad q, Size photo) => [for (final p in q.scaled(photo)) (p.dx, p.dy)];

PageQuad quadFromPixels(List<(double, double)> c, Size photo) {
  Offset at(int i) => Offset(c[i].$1 / photo.width, c[i].$2 / photo.height);
  return PageQuad(at(0), at(1), at(2), at(3));
}
