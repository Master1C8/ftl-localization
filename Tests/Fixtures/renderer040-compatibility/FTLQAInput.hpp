#pragma once
#include <string>

// Finite QA route only. No arbitrary keys, typing, saves or game commands.
inline bool FTLQAInputAllowed(const std::string& scene,const std::string& action,int x,int y) {
    if(action=="click")
        return (scene=="menu"&&((x==1105&&y==538)||(x==1078&&y==365))) ||
               (scene=="hangar"&&x==1160&&y==52);
    if(action=="hover")
        return (scene=="hangar"&&x==494&&y==548) ||
               (scene=="equipment"&&y==190&&(x==420||x==315||x==525||x==210||x==630||x==735));
    return (scene=="settings"&&action=="escape") || (scene=="event"&&action=="1") ||
           (scene=="gameplay"&&(action=="i"||action=="space"));
}
