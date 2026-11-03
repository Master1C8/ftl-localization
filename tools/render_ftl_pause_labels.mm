// Native-size font asset compiler, not a screenshot editor. Logical approved
// strings are shaped by CoreText using explicit locale font/direction bindings.
#import <Foundation/Foundation.h>
#include <CoreText/CoreText.h>
#include <CoreGraphics/CoreGraphics.h>
#include <ImageIO/ImageIO.h>
#include <vector>
#include <cmath>
#include <cstdio>
#include "../native/FTLCoreTextParagraph.hpp"

int main(int argc,char **argv) {
    if(argc!=3)return 2;
    @autoreleasepool {
        auto input=[NSData dataWithContentsOfFile:[NSString stringWithUTF8String:argv[1]]];
        NSDictionary *plan=[NSJSONSerialization JSONObjectWithData:input options:0 error:nil];
        NSArray *locales=plan[@"locales"];
        if(![locales isKindOfClass:[NSArray class]]||locales.count!=21)return 3;
        NSString *asset=plan[@"asset"];
        if(![asset isEqual:@"Text_pause1.png"]&&![asset isEqual:@"Text_pause2.png"])return 4;
        bool second=[asset isEqual:@"Text_pause2.png"];
        NSString *folder=[NSString stringWithUTF8String:argv[2]];
        if([[NSFileManager defaultManager] fileExistsAtPath:folder])return 5;
        if(![[NSFileManager defaultManager] createDirectoryAtPath:folder withIntermediateDirectories:YES attributes:nil error:nil])return 6;
        NSMutableArray *results=[NSMutableArray array];
        NSMutableSet *seen=[NSMutableSet set];
        for(NSDictionary *entry in locales) {
            NSString *locale=entry[@"locale"],*text=entry[@"text"],*face=entry[@"font"];
            if(!locale.length||[seen containsObject:locale]||!text.length||!face.length)return 7;
            [seen addObject:locale];
            CTFontRef font=CTFontCreateWithName((__bridge CFStringRef)face,44,nullptr);
            auto attributed=FTLAttributedParagraph((__bridge CFStringRef)text,font,[entry[@"rtl"] boolValue]);
            CTLineRef line=CTLineCreateWithAttributedString(attributed);
            CGMutablePathRef path=CGPathCreateMutable();
            NSMutableArray *resolved=[NSMutableArray array];
            auto runs=CTLineGetGlyphRuns(line);
            for(CFIndex n=0;n<CFArrayGetCount(runs);++n) {
                auto run=(CTRunRef)CFArrayGetValueAtIndex(runs,n);
                auto actual=(CTFontRef)CFDictionaryGetValue(CTRunGetAttributes(run),kCTFontAttributeName);
                CFStringRef name=CTFontCopyPostScriptName(actual);
                if(CFEqual(name,CFSTR("LastResort")))return 8;
                auto url=(CFURLRef)CTFontCopyAttribute(actual,kCTFontURLAttribute);
                [resolved addObject:@{@"face":(__bridge NSString*)name,@"file":url?[(NSURL*)url path]:@"unavailable"}];
                if(url)CFRelease(url);CFRelease(name);
                std::vector<CGGlyph> glyphs(CTRunGetGlyphCount(run));
                std::vector<CGPoint> positions(glyphs.size());
                CTRunGetGlyphs(run,CFRangeMake(0,0),glyphs.data());
                CTRunGetPositions(run,CFRangeMake(0,0),positions.data());
                for(size_t i=0;i<glyphs.size();++i) {
                    if(!glyphs[i])return 9;
                    auto glyph=CTFontCreatePathForGlyph(actual,glyphs[i],nullptr);
                    if(glyph) {
                        auto move=CGAffineTransformMakeTranslation(positions[i].x,positions[i].y);
                        CGPathAddPath(path,&move,glyph);CFRelease(glyph);
                    }
                }
            }
            CGRect box=CGPathGetBoundingBox(path);
            if(box.size.width<=0||box.size.height<=0)return 10;
            double scale=std::min(32.0/box.size.height,236.0/box.size.width);
            if(scale*box.size.height<18)return 11; // No tiny fallback accepted.
            // Quartz bitmap coordinates are bottom-up; the source visual center
            // is27px from the PNG top. Glyphs are transformed once at native size.
            auto matrix=CGAffineTransformMake(scale,0,0,scale,128-CGRectGetMidX(box)*scale,64-27-CGRectGetMidY(box)*scale);
            auto finalPath=CGPathCreateCopyByTransformingPath(path,&matrix);
            std::vector<uint8_t> pixels(256*64*4);
            auto colors=CGColorSpaceCreateDeviceRGB();
            auto context=CGBitmapContextCreate(pixels.data(),256,64,8,256*4,colors,kCGImageAlphaPremultipliedLast);
            if(!context)return 12;
            CGContextSetShouldAntialias(context,false);
            CGContextSetLineJoin(context,kCGLineJoinMiter);CGContextSetMiterLimit(context,2);
            CGFloat glowValues[]={121/255.,242/255.,253/255.,0.65};
            auto glow=CGColorCreate(colors,glowValues);
            CGContextSetShadowWithColor(context,CGSizeZero,3,glow);
            CGContextSetRGBStrokeColor(context,second?235/255.:201/255.,second?245/255.:208/255.,second?229/255.:197/255.,1);
            CGContextSetLineWidth(context,4);
            CGContextAddPath(context,finalPath);CGContextStrokePath(context);
            CGContextSetShadowWithColor(context,CGSizeZero,0,nullptr);
            CGContextSetRGBFillColor(context,50/255.,85/255.,94/255.,192/255.);
            CGContextAddPath(context,finalPath);CGContextFillPath(context);
            auto image=CGBitmapContextCreateImage(context);
            NSString *destination=[folder stringByAppendingPathComponent:[locale stringByAppendingString:@".png"]];
            auto url=[NSURL fileURLWithPath:destination];
            auto writer=CGImageDestinationCreateWithURL((__bridge CFURLRef)url,CFSTR("public.png"),1,nullptr);
            if(!writer)return 13;
            CGImageDestinationAddImage(writer,image,nullptr);
            if(!CGImageDestinationFinalize(writer))return 14;
            [results addObject:@{@"locale":locale,@"text":text,@"font":face,@"resolvedFonts":resolved,
                @"sourceGlyphBounds":@[@(box.origin.x),@(box.origin.y),@(box.size.width),@(box.size.height)],
                @"nativeBodyHeight":@(scale*box.size.height),@"nativeBodyWidth":@(scale*box.size.width),
                @"width":@256,@"height":@64,@"oneLine":@YES,@"shaping":@"actual CoreText logical string",
                @"visual":@"pending-blind-native-size-review",@"nativeAssetLoad":@"not-run"}];
            CFRelease(writer);CFRelease(image);CFRelease(glow);CFRelease(context);CFRelease(colors);
            CFRelease(finalPath);CFRelease(path);CFRelease(line);CFRelease(attributed);CFRelease(font);
        }
        auto receipt=[NSJSONSerialization dataWithJSONObject:@{@"asset":asset,@"locales":results,@"count":@21,
            @"format":@"native-size PNG RGBA on transparency; no resampling or screenshot editing"} options:NSJSONWritingPrettyPrinted error:nil];
        if(![receipt writeToFile:[folder stringByAppendingPathComponent:@"render.json"] options:NSDataWritingWithoutOverwriting error:nil])return 15;
        std::printf("Rendered one pause asset across21 locales; native-size blind review remains pending.\n");
    }
}
