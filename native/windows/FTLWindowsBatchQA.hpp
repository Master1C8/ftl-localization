// Temporary, compile-time-only command bridge for one owned native QA process.
// Product builds do not include this header or expose this command channel.
static unsigned qaBatchSerial=0,qaBatchReported=0;
static std::string qaBatchCode,qaBatchView,qaBatchTooltipKey;
static bool qaBatchCaptionSeen=false,qaBatchTooltipSeen=false,qaBatchStartPending=false;
static int qaBatchX=0,qaBatchY=0;
static ULONGLONG qaBatchIssued=0;
static ULONGLONG qaBatchEventLastPainted=0;

void qaBatchObserveText(const std::string& text,int nativeSize){
    if(!qaBatchSerial||locale()!=qaBatchCode)return;
    if(qaBatchView=="chooser"){
        for(const auto& row:qaBatchHeadings)
            if(qaBatchCode==row.locale&&text==row.text)qaBatchCaptionSeen=true;
    }else{
        for(const auto& row:compiledCaptions())
            if(qaBatchCode==row.locale&&row.rule.matches(text,nativeSize,qaBatchCode)){qaBatchCaptionSeen=true;break;}
    }
    if(qaBatchView=="tooltip")for(const auto& row:qaBatchTooltips)
        if(qaBatchCode==row.locale&&text.find(row.text)!=std::string::npos){
            qaBatchTooltipSeen=true;qaBatchTooltipKey=row.key;break;
        }
    if(qaBatchView=="hud")for(const auto& row:qaEventExpected)
        if(qaBatchCode==row.locale&&text.compare(0,std::strlen(row.text),row.text)==0)
            qaBatchEventLastPainted=GetTickCount64();
}

void qaBatchReadCommand(unsigned char* app){
    static ULONGLONG checked=0;ULONGLONG now=GetTickCount64();
    if(now-checked<200)return;checked=now;
    std::wstring path=qaPersonal+L"\\qa-batch-command.txt";
    HANDLE file=CreateFileW(path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE)return;
    char bytes[256]={0},code[64]={0},view[24]={0},extra=0;DWORD length=0;
    bool read=ReadFile(file,bytes,sizeof(bytes)-1,&length,nullptr)!=FALSE;CloseHandle(file);
    if(!read||!length||length>=sizeof(bytes)-1)return;
    unsigned serial=0;int x=0,y=0;
    int fields=std::sscanf(bytes,"%u %63s %23s %d %d %c",&serial,code,view,&x,&y,&extra);
    if(fields!=3&&fields!=5)return;
    if(serial==qaBatchSerial)return;
    if(!serial||serial<qaBatchSerial||serial>256)fatal("Invalid QA batch serial");
    bool known=false;for(const char* allowed:localeCodes)if(!std::strcmp(code,allowed))known=true;
    std::string scene=view;
    if(!known||(scene!="settings"&&scene!="hangar"&&scene!="chooser"&&scene!="tooltip"&&scene!="event"&&scene!="hud"))fatal("Invalid QA batch locale or scene");
    bool pointerScene=scene=="tooltip"||scene=="hud";
    if((scene=="tooltip"&&fields!=5)||(scene=="hud"&&fields!=3&&fields!=5)||
       (pointerScene&&(x<0||x>=1280||y<0||y>=720))||(!pointerScene&&fields!=3))fatal("Invalid QA batch pointer bounds");
    if(!app[0x10]&&scene!="event"&&scene!="hud")fatal("QA batch cannot reopen menus from an active run");
    if(!app[0x10]&&qaBatchCode!=code)fatal("Native event text is cached; use a fresh game per locale");
    if(scene=="hud"&&(app[0x10]||qaBatchView!="event"||qaBatchReported!=qaBatchSerial||!qaEventPainted))fatal("HUD continuation requires the verified current event");
    qaBatchSerial=serial;qaBatchCode=code;qaBatchView=scene;qaBatchX=x;qaBatchY=y;
    qaBatchCaptionSeen=false;qaBatchTooltipSeen=false;qaBatchTooltipKey.clear();qaEventPainted=false;
    GameString value{qaBatchCode.c_str(),uint32_t(qaBatchCode.size()),{}};
    using Language=void (__attribute__((thiscall)) *)(void*,const GameString*);
    at<Language>(0x5ca1f0)(at<void*>(0x919880),&value);
    if(locale()!=qaBatchCode)fatal("QA batch native locale differs");
    verifyNativeCrewName();
    if(app[0x10]){
        // These are the supported native open flags already used by this
        // adapter's guarded scene assertions, confined to the owned QA game.
        app[0x2060]=0;app[0x35b4]=0;app[0x12cc]=0;
        if(scene=="settings"){
            using Open=void (__attribute__((thiscall)) *)(void*,bool);
            at<Open>(0x584f50)(app+0x205c,true);
        }else if(scene=="chooser"){
            auto** pointers=reinterpret_cast<void***>(app+0x35b0+0x1c);
            if(!pointers[0]&&!pointers[1])at<Chooser>(0x584c90)(app+0x35b0);
            else if(pointers[1]-pointers[0]!=32)fatal("QA chooser does not contain32 native controls");
            // Native MouseClick stores the selected integer at +0x28
            // (supported EXE 0x582722). Opening without its -1 sentinel lets
            // the application consume stale index0 as an immediate choice.
            *reinterpret_cast<int*>(app+0x35b0+0x28)=-1;
            app[0x35b4]=1;
        }else{
            at<Chooser>(0x4ca160)(app+0x10);
            qaBatchStartPending=scene=="event";
        }
    }else qaBatchStartPending=false;
    if(scene=="hud"){
        auto* gui=*reinterpret_cast<unsigned char**>(app+8);
        auto** begin=*reinterpret_cast<unsigned char***>(gui+0x170c);
        auto** end=*reinterpret_cast<unsigned char***>(gui+0x1710);
        if(end<begin||end-begin>32)fatal("Unsupported native GUI window vector");
        unsigned open=0;unsigned char* modal=nullptr;for(auto** p=begin;p!=end;++p)if(*p&&(*p)[4]){
            modal=*p;
            ++open;auto* table=*reinterpret_cast<uintptr_t**>(*p);
            log("qa-batch-modal vtableRVA="+std::to_string(reinterpret_cast<uintptr_t>(table)-imageBase)+" moveRVA="+std::to_string(table[9]-imageBase)+" clickRVA="+std::to_string(table[10]-imageBase));
        }
        if(open!=1)fatal("Continuation requires exactly one native modal window");
        bool rtlChoice=qaBatchCode=="he-vnrevival"||qaBatchCode=="ar-vnrevival"||qaBatchCode=="fa-vnrevival";
        if(rtlChoice&&(qaChoiceBoundWindow!=modal||!qaChoiceGeometryBound))fatal("Visible RTL choice and native hitbox are not bound");
        if(fields==3){
            // START_GAME has exactly one source-bound Continue choice. Use
            // its real current native rectangle, never a fixed translated y.
            if(*reinterpret_cast<uintptr_t*>(modal)!=imageBase+0x50d2e4)fatal("Continuation modal is not the supported native ChoiceBox");
            struct Rect {int x,y,width,height;};
            auto* first=*reinterpret_cast<Rect**>(modal+0x4c);
            auto* last=*reinterpret_cast<Rect**>(modal+0x50);
            if(last-first!=1||first->width<=0||first->height<=0||first->x<0||first->y<0||first->x+first->width>1280||first->y+first->height>720)fatal("Continuation requires one visible bounded native choice");
            x=first->x+first->width/2;y=first->y+first->height/2;
        }
        *at<int*>(0x9156e0)=x;*at<int*>(0x9156e4)=y;
        using Move=void (__attribute__((thiscall)) *)(void*,int,int);
        using Click=void (__attribute__((thiscall)) *)(void*,int,int,bool);
        // Supported GameGUI dispatch:0x535a72 walks +0x170c..1710;
        // 0x535dc0 invokes the open window's real virtual MouseClick.
        at<Move>(0x535e00)(gui,x,y);
        if(*reinterpret_cast<int*>(modal+0x58)!=0)fatal("Native hover did not select the single continuation choice");
        at<Click>(0x535a20)(gui,x,y,app[5]!=0);
        qaBatchEventLastPainted=GetTickCount64();
        log("qa-batch-continuation nativeGUI=1 openModalsBefore=1 x="+std::to_string(x)+" y="+std::to_string(y));
    }
    qaBatchIssued=GetTickCount64();
    log("qa-batch-issued serial="+std::to_string(serial)+" locale="+qaBatchCode+" scene="+qaBatchView);
}

void qaBatchFrame(void* self){
    auto* app=static_cast<unsigned char*>(self);
    static bool idleRecorded=false;
    if(!qaBatchSerial&&app[0x10]&&!app[0x35b4]&&!idleRecorded){log("qa-batch-idle menu=1");idleRecorded=true;}
    qaBatchReadCommand(app);
    if(!qaBatchSerial)return;
    using Pointer=void (__attribute__((thiscall)) *)(void*,int,int);
    if(qaBatchView=="tooltip"&&app[0x10]&&app[0x12cc]){
        // MainMenu::OnLoop (supported EXE 0x4d1d06..0x4d1d1c) reapplies
        // these game-owned logical coordinates before rendering every frame.
        // Set them inside the owned QA process; never move the OS/browser cursor.
        *at<int*>(0x9156e0)=qaBatchX;*at<int*>(0x9156e4)=qaBatchY;
        at<Pointer>(0x4d1a00)(app+0x10,qaBatchX,qaBatchY);
    }
    if(qaBatchStartPending&&GetTickCount64()-qaBatchIssued>2000){
        if(!app[0x10]||!app[0x12cc]||app[0x35b4])fatal("QA batch event requires the owned native hangar");
        *at<int*>(0x9156e0)=1160;*at<int*>(0x9156e4)=52;
        at<Pointer>(0x4d1a00)(app+0x10,1160,52);at<Pointer>(0x4d48c0)(app+0x10,1160,52);
        qaBatchStartPending=false;
    }
    bool state=false,painted=qaBatchCaptionSeen;
    if(qaBatchView=="settings")state=app[0x10]&&app[0x2060]&&!app[0x35b4];
    if(qaBatchView=="chooser")state=app[0x10]&&app[0x35b4];
    if(qaBatchView=="hangar"||qaBatchView=="tooltip")state=app[0x10]&&app[0x12cc]&&!app[0x2060]&&!app[0x35b4];
    if(qaBatchView=="tooltip")painted=qaBatchTooltipSeen;
    if(qaBatchView=="event"){state=!app[0x10]&&!app[0x35b4];painted=qaEventPainted;}
    if(qaBatchView=="hud"){
        auto* gui=*reinterpret_cast<unsigned char**>(app+8);
        auto** begin=*reinterpret_cast<unsigned char***>(gui+0x170c);
        auto** end=*reinterpret_cast<unsigned char***>(gui+0x1710);
        if(end<begin||end-begin>32)fatal("Unsupported native GUI window vector");
        unsigned open=0;for(auto** p=begin;p!=end;++p)if(*p&&(*p)[4])++open;
        state=!app[0x10]&&!app[0x35b4]&&open==0&&GetTickCount64()-qaBatchEventLastPainted>=1500;
    }
    if(state&&painted&&locale()==qaBatchCode&&GetTickCount64()-qaBatchIssued>=1500&&qaBatchReported!=qaBatchSerial){
        qaBatchReported=qaBatchSerial;
        log("qa-batch-ready serial="+std::to_string(qaBatchSerial)+" locale="+qaBatchCode+" scene="+qaBatchView+" nativeState=1 sourceTextPainted=1 tooltipKey="+qaBatchTooltipKey);
    }
}
