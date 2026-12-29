    static TWeakObjectPtr<APawn> Player;
    static FString PlayerName,EffectClip;
    static float EffectRemaining=0;
    static float EffectDuration=0;
    static TArray<TWeakObjectPtr<UTextRenderComponent>> Labels;
    static const TArray<FSlateBrush>& ClientGlyphs(bool Menu=false)
    {
            auto Make=[](const TCHAR* Source){
                auto Sheet=Art(Source,256,256);
                TArray<FSlateBrush> Result;
                for(int I=0;I<95;++I)
                {
                    FVector2f P((I%12)*10.f,(I/12)*13.f);
                    auto B=Sheet;
                    B.SetUVRegion(FBox2f((P+FVector2f(.3f,.3f))/256.f,(P+FVector2f(9.7f,12.7f))/256.f));
                    Result.Add(B);
                }
                return Result;
            };
        static const auto Glyphs=Make(TEXT("font"));
        static const auto Face=Make(TEXT("menuface"));
        return Menu?Face:Glyphs;
    }
    // ROM/119/51 contains a 12-column ASCII sheet with 10 by 13 pixel cells.
    class SClientText final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SClientText) {} SLATE_END_ARGS()
        FString Value;
        FLinearColor Tint;
        float Advance=0, Height=0;
        FVector2D Extent=FVector2D::ZeroVector;
        void Construct(const FArguments&,FString In,int32 Size,FLinearColor Color)
        {
            Value=MoveTemp(In);
            Tint=Color;
            Advance=Size*.76f;
            Height=Size*1.34f;
            int N=0,Max=0,Lines=1;
            for(TCHAR Ch:Value)
            {
                if(Ch=='\n'){N=0;++Lines;}
                else Max=FMath::Max(Max,++N);
            }
            Extent=FVector2D(Max*Advance,Lines*Height);
        }
        virtual FVector2D ComputeDesiredSize(float) const override {return Extent;}
        virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geo,const FSlateRect&,FSlateWindowElementList& Out,
            int32 Layer,const FWidgetStyle& Style,bool) const override
        {
            const auto& Glyphs=ClientGlyphs(true);
            float X=0,Y=0;
            const float Step=Extent.X>0?FMath::Min(Advance,float(Geo.GetLocalSize().X/Extent.X)*Advance):Advance;
            for(TCHAR Ch:Value)
            {
                if(Ch=='\n'){X=0;Y+=Height;continue;}
                if(Ch>32 && Ch<=126)
                {
                    auto G=Geo.ToPaintGeometry(FVector2f(Step*1.12f,Height),FSlateLayoutTransform(FVector2f(X,Y)));
                    const auto Shadow=Geo.ToPaintGeometry(FVector2f(Step*1.12f,Height),FSlateLayoutTransform(FVector2f(X+.72f,Y+.84f)));
                    FSlateDrawElement::MakeBox(Out,Layer,Shadow,&Glyphs[Ch-32],ESlateDrawEffect::NoPixelSnapping,
                        FLinearColor(0,0,.025f,.82f)*Style.GetColorAndOpacityTint());
                    FSlateDrawElement::MakeBox(Out,Layer+1,G,&Glyphs[Ch-32],ESlateDrawEffect::NoPixelSnapping,
                        Tint*Style.GetColorAndOpacityTint());
                }
                X+=Step;
            }
            return Layer+1;
        }
    };

    class SNavigation final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SNavigation) {} SLATE_END_ARGS()
        int Zone=0;
        bool ShowDial=true;
        float Zoom=0;
        FVector2f Center=FVector2f::ZeroVector;
        TArray<FVector> Points;
        void Construct(const FArguments&){}
        virtual FVector2D ComputeDesiredSize(float) const override {return FVector2D::ZeroVector;}
        virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geo,const FSlateRect&,FSlateWindowElementList& Out,
            int32 Layer,const FWidgetStyle&,bool) const override
        {
            const FVector2f Size(Geo.GetLocalSize());
            auto Draw=[&](const FSlateBrush* B,FVector2f P,FVector2f S,FLinearColor C,int L){
                FSlateDrawElement::MakeBox(Out,Layer+L,Geo.ToPaintGeometry(S,FSlateLayoutTransform(P)),B,ESlateDrawEffect::None,C);
            };
            // The DAT stores the upper left quarter of both circular sprites.
            auto Quadrants=[&](const FSlateBrush& Source,FVector2f Mid,FVector2f Half,FLinearColor Color,int L){
                for(int I=0;I<4;++I)
                {
                    auto Tile=Source;
                    Tile.Mirroring=I==3?ESlateBrushMirrorType::Both:I==2?ESlateBrushMirrorType::Vertical:
                        I==1?ESlateBrushMirrorType::Horizontal:ESlateBrushMirrorType::NoMirror;
                    Draw(&Tile,Mid-FVector2f((I&1)?0:Half.X,(I&2)?0:Half.Y),Half,Color,L);
                }
            };
            static FSlateBrush Dial=Art(TEXT("compass"),32,32);
            static FSlateBrush Red=Art(TEXT("markred"),8,8),Green=Art(TEXT("markgree"),8,8),Blue=Art(TEXT("markblue"),8,8);
            if(Zoom==0 && Player.IsValid())
            {
                auto* PC=Cast<APlayerController>(Player->GetController());
                if(PC && PC->PlayerCameraManager)
                {
                    int Width=0,Height=0;
                    PC->GetViewportSize(Width,Height);
                    const float Age=EffectDuration-EffectRemaining;
                    if(Width && Height && Age<EffectDuration)
                    {
                        const float T=Age/EffectDuration;
                        const bool Craft=EffectClip.StartsWith(TEXT("BattleField_s"));
                        const bool Burst=EffectClip.EndsWith(TEXT("2"));
                        const FLinearColor Hue=EffectClip.Contains(TEXT("_sf"))?FLinearColor(1,.18,.04):
                            Craft?FLinearColor(1,.68,.12):EffectClip.Contains(TEXT("_mb"))?FLinearColor(.55,.2,1):FLinearColor(.32,.92,1);
                        auto* Brush=FCoreStyle::Get().GetBrush("WhiteBrush");
                        FVector Base=Player->GetActorLocation();
                        if(Craft) Base+=Player->GetActorForwardVector()*46;
                        static FSlateBrush Ring=Art(TEXT("field_ring"),64,64);
                        static FSlateBrush Flare=Art(TEXT("field_light"),64,64);
                        const float Strength=Burst?FMath::Sin(PI*T):FMath::Sin(PI*(.12f+.76f*T));
                        const bool Gather=EffectClip.EndsWith(TEXT("0"));
                        const bool Failed=EffectClip.Contains(TEXT("_sf"));
                        const float Radius=Craft?42.f:95.f;
                        FVector2D Origin,Edge;
                        const FVector EffectCenter=Base+FVector(0,0,Craft?18:-77);
                        FVector Right=PC->PlayerCameraManager->GetCameraRotation().RotateVector(FVector::RightVector);
                        if(PC->ProjectWorldLocationToScreen(EffectCenter,Origin) &&
                           PC->ProjectWorldLocationToScreen(EffectCenter+Right*Radius,Edge))
                        {
                            FVector2f P(Origin.X*Size.X/Width,Origin.Y*Size.Y/Height);
                            float R=FMath::Clamp(float(FVector2D::Distance(Edge,Origin)*Size.X/Width),8.f,360.f);
                            for(int I=0;I<2;++I)
                            {
                                float Wave=FMath::Frac(T+I*.5f);
                                float D=R*(.45f+(Gather?1.f-Wave:Wave));
                                // Project a horizontal circle at the actual camera elevation.
                                const FVector View=(PC->PlayerCameraManager->GetCameraLocation()-EffectCenter).GetSafeNormal();
                                FVector2f Half(D,Craft?D:D*FMath::Max(.035f,float(FMath::Abs(View.Z))));
                                Draw(&Ring,P-Half,Half*2,Hue.CopyWithNewOpacity(Strength*FMath::Sin(PI*Wave)),0);
                            }
                            float D=R*(Burst?1.5f:.88f);
                            Draw(&Flare,P-FVector2f(D,D),FVector2f(2*D,2*D),Hue.CopyWithNewOpacity(Strength*.7f),0);
                        }
                        for(int J=0;J<28;++J)
                        {
                            float U=FMath::Frac(T+J*.618f);
                            float A=J*2.4f+T*3;
                            auto OrbitRadius=[&](float Time,float Cycle){
                                if(Burst) return (Craft?58.f:98.f)*Time*(2.f-Time);
                                return (Craft?22.f:57.f)*(Gather?1.f-Cycle*.8f:1.f-Cycle*.35f);
                            };
                            auto Elevation=[&](float Time,float Cycle){
                                if(Failed && Burst) return 85.f*Time*(1.f-Time)-68.f*Time*Time;
                                return Craft?-15.f+Cycle*68.f:-80.f+Cycle*175.f;
                            };
                            float R=OrbitRadius(T,U);
                            FVector2D Screen;
                            FVector W=Base+FVector(R*FMath::Cos(A),R*FMath::Sin(A),Elevation(T,U));
                            if(!PC->ProjectWorldLocationToScreen(W,Screen)) continue;
                            FVector2f P(Screen.X*Size.X/Width,Screen.Y*Size.Y/Height);
                            float K=FMath::Sin(PI*U)*Strength;
                            FVector2D Tip;
                            if(!PC->ProjectWorldLocationToScreen(W+Right*(1.f+K*5.f),Tip)) continue;
                            float D=FMath::Clamp(float(FVector2D::Distance(Tip,Screen)*Size.X/Width),.65f,16.f);
                            static FSlateBrush Dust=Art(TEXT("field_dust"),64,64);
                            if(J%4==0)
                            {
                                const float ExtentPx=D*(Burst?5.f:3.f);
                                Draw(&Dust,P-FVector2f(ExtentPx,ExtentPx),FVector2f(2*ExtentPx,2*ExtentPx),
                                    FLinearColor::White.CopyWithNewOpacity(K*.85f),1);
                            }
                            // Project the earlier positions of each mote along its orbit.
                            for(int Trail=1;Trail<=4;++Trail)
                            {
                                const float Delay=Trail*.014f;
                                if(U<Delay || T<Delay) break;
                                const float Angle=A-Delay*3;
                                const float Distance=OrbitRadius(T-Delay,U-Delay);
                                const FVector Past=Base+FVector(Distance*FMath::Cos(Angle),Distance*FMath::Sin(Angle),
                                    Elevation(T-Delay,U-Delay));
                                FVector2D Pixel;
                                if(!PC->ProjectWorldLocationToScreen(Past,Pixel)) continue;
                                const float Glow=D*(2.5f-Trail*.34f);
                                Draw(&Flare,FVector2f(Pixel.X*Size.X/Width-Glow,Pixel.Y*Size.Y/Height-Glow),
                                    FVector2f(2*Glow,2*Glow),Hue.CopyWithNewOpacity(K*(5-Trail)*.12f),0);
                            }
                            Draw(Brush,P-FVector2f(D,.6f),FVector2f(D*2,1.2f),Hue.CopyWithNewOpacity(K),0);
                            Draw(Brush,P-FVector2f(.6f,D),FVector2f(1.2f,D*2),Hue.CopyWithNewOpacity(K),0);
                        }
                    }
                    auto Nameplate=[&](FVector World,const FString& Name,FLinearColor Color,bool Self){
                        FVector2D Screen;
                        if(!Width || !Height || !PC->ProjectWorldLocationToScreen(World,Screen)) return;
                        double Dist=FVector::Distance(PC->PlayerCameraManager->GetCameraLocation(),World);
                        float Scale=Self?1.f:FMath::Clamp(float(1050./FMath::Max(1.,Dist)),.4f,1.f);
                        float Step=11.1f*Scale;
                        FVector2f Pos(Screen.X*Size.X/Width-Step*Name.Len()*.5f,Screen.Y*Size.Y/Height-10*Scale);
                        const auto& Glyphs=ClientGlyphs();
                        for(TCHAR Ch:Name)
                        {
                            if(Ch>32 && Ch<=126)
                            {
                                const FVector2f Cell(Step*1.18f,20*Scale);
                                Draw(&Glyphs[Ch-32],Pos+FVector2f(1,1),Cell,FLinearColor::Black,0);
                                Draw(&Glyphs[Ch-32],Pos,Cell,Color,1);
                            }
                            Pos.X+=Step;
                        }
                    };
                    for(auto& AnchorText:Labels)
                    {
                        if(!AnchorText.IsValid() || !AnchorText->GetOwner() || AnchorText->GetOwner()->IsHidden()) continue;
                        auto Value=AnchorText->Text.ToString();
                        if(Value.IsEmpty()) continue;
                        Nameplate(AnchorText->GetComponentLocation(),Value,FLinearColor::FromSRGBColor(AnchorText->TextRenderColor),false);
                    }
                    Nameplate(Player->GetActorLocation()+FVector(0,0,118),PlayerName,FLinearColor::White,true);
                }
            }
            if(!ShowDial && Zoom==0) return Layer;
            const FVector2f Origin(86,Size.Y-191);
            float Scale=1;
            FVector2f Offset=FVector2f::ZeroVector;
            if(Zoom>0)
            {
                static FSlateBrush South=Art(TEXT("Map230"),512,512),North=Art(TEXT("Map231"),512,512),West=Art(TEXT("Map100"),512,512);
                Scale=(Zoom<1?Size.Y:Size.X)*Zoom/512.f;
                const FVector2f Half=Size*(.5f/Scale);
                FVector2f Focus=Center;
                Focus.X=Half.X>=256?256:FMath::Clamp(Center.X,Half.X,512.f-Half.X);
                Focus.Y=Half.Y>=256?256:FMath::Clamp(Center.Y,Half.Y,512.f-Half.Y);
                Offset=(Center-Focus)*Scale;
                Draw(FCoreStyle::Get().GetBrush("WhiteBrush"),FVector2f::ZeroVector,Size,FLinearColor::Black,0);
                Draw(Zone==100?&West:Zone==230?&South:&North,Size*.5f-Center*Scale+Offset,FVector2f(512,512)*Scale,FLinearColor(.28f,.28f,.28f),1);
                if(Zone==100)
                {
                    static FSlateBrush Circle=Art(TEXT("scancirc"),64,64);
                    const auto& Letters=ClientGlyphs();
                    auto Hunt=[&](FVector2f Spot,float Radius,const FString& Caption,FVector2f Start){
                        const FVector2f MapOrigin=Size*.5f-Center*Scale+Offset;
                        Quadrants(Circle,MapOrigin+Spot*Scale,FVector2f(Radius,Radius)*Scale,FLinearColor(.47f,.51f,.64f,.24f),2);
                        FVector2f At=MapOrigin+Start*Scale;
                        const FVector2f Cell=FVector2f(7,10)*Scale;
                        for(TCHAR Ch:Caption)
                        {
                            if(Ch>32 && Ch<=126)
                            {
                                const auto* Letter=&Letters[Ch-32];
                                Draw(Letter,At+FVector2f(.45f,.45f)*Scale,Cell,FLinearColor(.7f,.61f,.46f,.5f),2);
                                Draw(Letter,At,Cell,FLinearColor(.24f,.004f,.003f),3);
                            }
                            At.X+=6.1f*Scale;
                        }
                    };
                    Hunt(FVector2f(283.6f,264),17.5f,TEXT("Goliath Beetle"),FVector2f(304,257));
                    Hunt(FVector2f(256,292),14,TEXT("Jaggedy-Eared Jack"),FVector2f(128,276));
                }
            }
            else Quadrants(Dial,Origin,FVector2f(40,20),FLinearColor(1,1,1,.52f),1);
            for(const auto& Point:Points)
            {
                FVector2f P(Point.X,Point.Y);
                P=Zoom>0?Size*.5f+(P-Center)*Scale+Offset:Origin+P;
                float R=Zoom>0?6.f:2.6f;
                Draw(Point.Z==0 || Point.Z==3?&Blue:Point.Z==1?&Green:&Red,P-FVector2f(R,R),FVector2f(R*2,R*2),FLinearColor::White,4);
            }
            return Layer+4;
        }
    };
    static TSharedPtr<SNavigation> Navigation;
    static TSharedPtr<SWidget> NavigationFrame;
