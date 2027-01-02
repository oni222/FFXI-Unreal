// Included inside RillUI. The DAT motion clip supplies the phase and clock.
// Positions remain in world centimetres until each sprite is projected.
static void PaintFieldEffect(APlayerController* PC,const APawn* Pawn,int Width,int Height,
    const FGeometry& Geo,FSlateWindowElementList& Out,int32 Layer)
{
    if(!Width || !Height || EffectRemaining<=0.f || EffectDuration<=0.f) return;
    const float T=FMath::Clamp(1.f-EffectRemaining/EffectDuration,0.f,1.f);
    const bool Craft=EffectClip.StartsWith(TEXT("BattleField_s"));
    const bool Failed=EffectClip.Contains(TEXT("_sf"));
    const bool Gather=EffectClip.EndsWith(TEXT("0"));
    const bool Release=EffectClip.EndsWith(TEXT("2"));
    const bool Travel=Release && !Craft && EffectTargeted;
    const FLinearColor Hue=Failed?FLinearColor(1,.11,.025):
        Craft?FLinearColor(1,.58,.075):EffectClip.Contains(TEXT("_mb"))?
        FLinearColor(.5,.12,1):FLinearColor(.18,.82,1);
    // Synthesis uses the moving midpoint of the palms until the crystal
    // opens. For a cast the target remains the end of the projectile path.
    const FVector Start=Craft && EffectTargeted ? EffectTarget : Pawn->GetActorLocation()+
        (Craft?Pawn->GetActorForwardVector()*46.+FVector(0,0,18):FVector::ZeroVector);
    const FVector Right=PC->PlayerCameraManager->GetCameraRotation().RotateVector(FVector::RightVector);
    const FVector2f Size(Geo.GetLocalSize());
    const FVector2f Scale(Size.X/Width,Size.Y/Height);
    static const auto Ring=Art(TEXT("field_ring"),64,64);
    static const auto Light=Art(TEXT("field_light"),64,64);
    static const auto Dust=Art(TEXT("field_dust"),64,64);

    auto Project=[&](FVector World,FVector2f& Point){
        FVector2D Pixel;
        if(!PC->ProjectWorldLocationToScreen(World,Pixel)) return false;
        Point=FVector2f(Pixel)*Scale;
        return true;
    };
    auto Pixels=[&](FVector World,FVector2f Point,float Cm){
        FVector2f Edge;
        if(!Project(World+Right*Cm,Edge)) return 0.f;
        return FMath::Min((Edge-Point).Size(),360.f);
    };
    auto Glow=[&](const FSlateBrush& Sprite,FVector2f Point,FVector2f Half,FLinearColor Tint,float Energy,int Order){
        if(Energy<.025f || Half.X<=0 || Half.Y<=0) return;
        // The dark pixels around the DAT sprites are unlit space. In Slate's
        // One / InverseSourceAlpha blend, RGB carries the light while the
        // low alpha keeps overlapping trails from darkening the scenery.
        Tint*=Energy*Energy;
        Tint.A=.025f*Energy;
        FSlateDrawElement::MakeBox(Out,Layer+Order,
            Geo.ToPaintGeometry(Half*2,FSlateLayoutTransform(Point-Half)),&Sprite,
            ESlateDrawEffect::PreMultipliedAlpha | ESlateDrawEffect::NoPixelSnapping,Tint);
    };
    auto Smooth=[](float X){
        X=FMath::Clamp(X,0.f,1.f);
        return X*X*(3.f-2.f*X);
    };
    // One-shot effects start only after the map server accepts the action.
    // A weapon stroke sweeps through a plane facing the attacker. Its tail
    // follows the same world-space curve, independent of camera orbit or FPS.
    const bool Weapon=EffectClip==TEXT("WeaponSkill");
    if(Weapon || EffectClip==TEXT("JobAbility"))
    {
        if(!EffectTargeted) return;
        const FVector Aim=(EffectTarget-Pawn->GetActorLocation()).GetSafeNormal2D();
        const FVector Across=Aim.IsNearlyZero()?Pawn->GetActorRightVector():
            FVector::CrossProduct(FVector::UpVector,Aim);
        const FLinearColor Color=Weapon?FLinearColor(1,.39f,.085f):FLinearColor(.29f,.92f,.52f);
        auto Spark=[&](const FSlateBrush& Sprite,FVector W,float Radius,FLinearColor Tint,float Strength){
            FVector2f P;
            if(Strength<=.02f || !Project(W,P)) return;
            const float R=Pixels(W,P,Radius);
            Glow(Sprite,P,FVector2f(R,R),Tint,Strength,1);
        };
        // Leave time for the DAT attack clip's wind-up before contact.
        const float Age=Weapon?(T-.28f)/.72f:T;
        if(Age<0.f) return;
        if(Weapon)
        {
            for(int I=0;I<22;++I)
            {
                const float U=Age*2.6f-I*.033f;
                if(U<0.f || U>1.f) continue;
                const float Arc=U*2.f-1.f;
                const FVector W=EffectTarget+Across*(Arc*67.f)+
                    FVector::UpVector*(Arc*-64.f)+Aim*(28.f*Arc*Arc-16.f);
                const float Power=(1.f-I/22.f)*FMath::Sin(PI*U);
                Spark(Light,W,20.f,Color,.64f*Power);
                Spark(Dust,W,8.f,FLinearColor::White,.75f*Power);
            }
        }
        const float Burst=Weapon?(Age-.17f)/.83f:Age;
        if(Burst<0.f) return;
        const float Fade=1.f-Smooth(Burst);
        const float Wave=1.f-(1.f-Burst)*(1.f-Burst);
        const FVector Source=EffectTarget+FVector::UpVector*(Weapon?0.f:120.f*Wave-69.f);
        Spark(Ring,Source,15.f+90.f*Wave,Color,.82f*Fade);
        Spark(Light,Source,50.f,Color,.63f*Fade);
        for(int J=0;J<20;++J)
        {
            const float A=2.399963f*J+(Weapon?0.f:Wave*2.8f);
            const float R=Weapon?(47.f+J%7*9.f)*Wave:36.f+12.f*FMath::Sin(A*2.f);
            const float Z=Weapon?(95.f-11.f*J)*Wave-56.f*Burst*Burst:(J%5-2)*15.f;
            const FVector W=Source+FVector(R*FMath::Cos(A),R*FMath::Sin(A),Z);
            Spark(Light,W,11.f,Color,.62f*Fade);
            Spark(Dust,W,7.f,FLinearColor::White,.65f*Fade);
        }
        return;
    }
    // During remote casts, reserve the start of the release clip for the
    // projectile. Both the detonation and the target ring share one clock.
    const float Arrival=Travel?.42f:0.f;
    auto Impact=[&](float Time){
        return Release?FMath::Max(0.f,(Time-Arrival)/(1.f-Arrival)):0.f;
    };
    auto CenterAt=[&](float Time)->FVector {
        if(!Travel) return Start;
        const float S=Smooth(Time/Arrival);
        return FMath::Lerp(Start,EffectTarget,S)+FVector(0,0,360.*S*(1.-S));
    };
    const float Hit=Impact(T);
    const float Power=Gather?Smooth(T*3.f):Release?1.f-Smooth((Hit-.26f)/.74f):1.f;
    const FVector Base=CenterAt(T);
    FVector2f Center;
    if(Project(Base,Center))
    {
        // Keep the charge between the hands, separate from the floor ring.
        const float Pulse=.92f+.08f*FMath::Cos(T*4.f*PI);
        const float Radius=Pixels(Base,Center,(Craft?34.f:45.f)*Pulse);
        const float Flash=Release?FMath::Sin(PI*FMath::Min(1.f,Hit*3.5f)):0.f;
        const float D=Radius*(1.f+Flash);
        Glow(Light,Center,FVector2f(D,D),Hue,Power*((Craft||Travel)?.54f:.23f)+Flash*.3f,0);
        if(Craft || Travel)
        {
            const float Core=Radius*.35f;
            const float Fade=Travel?1.f-Smooth(Hit*4.f):1.f;
            Glow(Light,Center,FVector2f(Core,Core),FLinearColor::White,Power*.5f*Fade,1);
        }
    }
    const FVector RingOrigin=Base+FVector(0,0,Craft?0:-77);
    FVector2f Origin;
    if(T>=Arrival && Project(RingOrigin,Origin))
    {
        const FVector View=(PC->PlayerCameraManager->GetCameraLocation()-RingOrigin).GetSafeNormal();
        const float Ratio=Craft?1.f:FMath::Max(.035f,float(FMath::Abs(View.Z)));
        const float R=Pixels(RingOrigin,Origin,Craft?45.f:105.f);
        for(int I=0;I<2;++I)
        {
            const float Wave=Release?FMath::Clamp((Hit-I*.12f)*1.2f,0.f,1.f):FMath::Frac(T+I*.5f);
            const float D=R*(Release?.24f+1.8f*Wave:.6f+(Gather?1.f-Wave:Wave)*.8f);
            Glow(Ring,Origin,FVector2f(D,D*Ratio),Hue,Power*FMath::Sin(PI*Wave)*.64f,0);
        }
    }
    for(int J=0;J<(Release?36:26);++J)
    {
        // Use independent angular and vertical spacing. Complementary golden
        // ratios here would collapse every mote onto a single thin helix.
        const float Cycle=FMath::Frac(T+J*.317f);
        const float K=FMath::Sin(PI*Cycle)*Power;
        if(K<.05f) continue;
        auto Mote=[&](float Time,float U){
            const float Spin=(J%2?1.f:-1.f)*(Time+(Gather?0.f:Release?2.f:1.f));
            const float A=J*2.399963f+Spin*(Craft?4.f:2.5f);
            const float Age=Impact(Time);
            const float Spread=Age*(2.f-Age);
            const float Charge=(Craft?35.f:66.f)*(1.f-U*.66f);
            const float R=Release?7.f+(Craft?68.f:105.f)*Spread:Charge;
            const float Lift=Craft?30.f:88.f;
            // Open the projectile continuously at impact. Its trail uses the
            // same curve, including samples taken before the hit.
            float Z=(U*2.f-1.f)*(Release?11.f+(Lift-11.f)*Smooth(Age*3.f):Lift);
            if(Release && Failed) Z=(65.f+(J%7)*12.f)*Age-148.f*Age*Age;
            return CenterAt(Time)+FVector(R*FMath::Cos(A),R*FMath::Sin(A),Z);
        };
        const FVector World=Mote(T,Cycle);
        FVector2f P;
        if(!Project(World,P)) continue;
        const float D=FMath::Clamp(Pixels(World,P,2.f+K*6.f),1.f,16.f);
        for(int Trail=1;Trail<=4;++Trail)
        {
            const float Delay=Trail*.014f;
            if(Cycle<Delay || T<Delay) break;
            FVector2f At;
            if(!Project(Mote(T-Delay,Cycle-Delay),At)) continue;
            const float Tail=D*(1.8f-Trail*.2f);
            Glow(Light,At,FVector2f(Tail,Tail),Hue,K*(5-Trail)*.072f,0);
        }
        Glow(Light,P,FVector2f(D,D),Hue,.68f*K,1);
        if(J%3==0)
            Glow(Dust,P,FVector2f(D*2,D*2),FLinearColor::White,K*.72f,1);
    }
}
