// layers.h - the 24 1x1 convolutions of YOLOv8n (n scale) at 640x640.
// Derived from the public model definition (ultralytics yolov8.yaml, width
// 0.25): C2f cv1/cv2, SPPF cv1/cv2 and the six final Detect convolutions.
// Check: 24 layers, 2*C*K*H*W summed = 1.671 GFLOP; 1.513 with the two
// upsample-fed layers at half cost; 157.3 Mflop each for those two. These are
// the team report's numbers (Table I, Sec. IV-A).
#pragma once

struct Layer1x1 {
    const char* name;
    int C, K, H;   // input channels, output channels, output height = width
    int Cu;        // > 0: upsample-fed; the first Cu input channels come from a 2x upsample
    bool silu;     // Detect's final convolutions have no activation
};

static const Layer1x1 kYolo1x1[] = {
    {"b2.C2f.cv1", 32, 32, 160, 0, true},   {"b2.C2f.cv2", 48, 32, 160, 0, true},
    {"b4.C2f.cv1", 64, 64, 80, 0, true},    {"b4.C2f.cv2", 128, 64, 80, 0, true},
    {"b6.C2f.cv1", 128, 128, 40, 0, true},  {"b6.C2f.cv2", 256, 128, 40, 0, true},
    {"b8.C2f.cv1", 256, 256, 20, 0, true},  {"b8.C2f.cv2", 384, 256, 20, 0, true},
    {"b9.SPPF.cv1", 256, 128, 20, 0, true}, {"b9.SPPF.cv2", 512, 256, 20, 0, true},
    {"h12.C2f.cv1", 384, 128, 40, 256, true}, {"h12.C2f.cv2", 192, 128, 40, 0, true},
    {"h15.C2f.cv1", 192, 64, 80, 128, true},  {"h15.C2f.cv2", 96, 64, 80, 0, true},
    {"h18.C2f.cv1", 192, 128, 40, 0, true}, {"h18.C2f.cv2", 192, 128, 40, 0, true},
    {"h21.C2f.cv1", 384, 256, 20, 0, true}, {"h21.C2f.cv2", 384, 256, 20, 0, true},
    {"d.box.P3", 64, 64, 80, 0, false},     {"d.cls.P3", 80, 80, 80, 0, false},
    {"d.box.P4", 64, 64, 40, 0, false},     {"d.cls.P4", 80, 80, 40, 0, false},
    {"d.box.P5", 64, 64, 20, 0, false},     {"d.cls.P5", 80, 80, 20, 0, false},
};
static const int kYolo1x1Count = sizeof(kYolo1x1) / sizeof(kYolo1x1[0]);
