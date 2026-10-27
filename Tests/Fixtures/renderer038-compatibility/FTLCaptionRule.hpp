#pragma once
#include <algorithm>
#include <string>
#include <vector>
#include <unordered_map>

// The native size identifies the original UI role. For example a weapon's
// short name uses size 12, while its identical full tooltip title uses 24.
struct FTLCaptionRule {
    std::string prefix, suffix;
    double width;
    bool dynamic;
    std::vector<int> nativeSizes;
    double height=0;
    double rtlPreferredCap=0, rtlYOffset=0;
    double alignmentBandHeight=0, minimumBrightness=0;
    double minimumCap=0;
    std::unordered_map<std::string,double> minimumCapByRuntimeCode;

    bool matches(const std::string& text, int nativeSize) const {
        if (!nativeSizes.empty() && std::find(nativeSizes.begin(), nativeSizes.end(), nativeSize) == nativeSizes.end()) return false;
        if (!dynamic) return text == prefix;
        return text.size() >= prefix.size() + suffix.size()
            && text.compare(0, prefix.size(), prefix) == 0
            && text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
    }
};
