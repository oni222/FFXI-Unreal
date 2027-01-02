#include "RillLogin.h"
#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElements.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/TextRenderActor.h"
#include "EngineUtils.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Algo/Find.h"
#include "Widgets/Images/SImage.h"
#include "Brushes/SlateNoResource.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Notifications/SProgressBar.h"


namespace RillUI
{
    static TSharedPtr<SWidget> Root, Hud;
    static TSharedPtr<SEditableTextBox> User, Pass;
    static TSharedPtr<SCheckBox> Materials, WhiteMage, CraftKit;
    static TArray<FString> Pending;
    static const FLinearColor Gold(.97f,.72f,.35f), Pale(.77f,.87f,.93f);
    static FSlateBrush Art(const TCHAR* Name,int W,int H,float Margin=0,bool Local=false)
    {
        FString Path=(Local?FPaths::ProjectSavedDir():FPaths::ProjectPluginsDir()/TEXT("RillLogin/Resources"))/(FString(Name)+TEXT(".png"));
        UTexture2D* Tex=FImageUtils::ImportFileAsTexture2D(Path);
        FSlateBrush B;
        if (!Tex) return *FCoreStyle::Get().GetBrush("WhiteBrush");
        Tex->AddToRoot();
        B.SetResourceObject(Tex);
        B.ImageSize=FVector2f(W,H);
        B.DrawAs=Margin?ESlateBrushDrawType::Box:ESlateBrushDrawType::Image;
        B.Margin=FMargin(Margin);
        return B;
    }
    static const FSlateBrush* Paper()
    {
        static FSlateBrush B=[](){
            auto Bg=Art(TEXT("newtex"),128,128);
            Bg.Tiling=ESlateBrushTileType::Both;
            return Bg;
        }();
        return &B;
    }
    // The DAT's scanlines cover a translucent pane that darkens towards
    // the bottom. The two highlights fade before reaching either corner.
    class SClientPane final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SClientPane) {} SLATE_END_ARGS()
        bool LogPane=false;
        void Construct(const FArguments&,bool InLog){LogPane=InLog;SetVisibility(EVisibility::HitTestInvisible);}
        virtual FVector2D ComputeDesiredSize(float) const override {return FVector2D::ZeroVector;}
        virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geo,const FSlateRect&,
                              FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle&,bool) const override
        {
            const FVector2f Size(Geo.GetLocalSize());
            if(Size.X<1 || Size.Y<1) return Layer;
            TArray<FSlateGradientStop> Stops;
            Stops.Emplace(FVector2f::ZeroVector,FLinearColor(.007f,.004f,.017f,LogPane?.03f:.15f));
            Stops.Emplace(FVector2f(0,Size.Y),FLinearColor(.009f,.002f,.055f,.94f));
            FSlateDrawElement::MakeGradient(Out,Layer,Geo.ToPaintGeometry(),MoveTemp(Stops),Orient_Horizontal);
            FSlateDrawElement::MakeBox(Out,Layer+1,Geo.ToPaintGeometry(),Paper(),ESlateDrawEffect::None,
                FLinearColor(.42f,.39f,.78f,LogPane?.43f:.57f));
            const float Fade=FMath::Min(Size.X*.18f,32.f);
            for(int I=0;I<2;++I)
            {
                const FLinearColor Color=I?FLinearColor(.58f,.49f,.95f,.84f):FLinearColor(1,.95f,.87f,.87f);
                const auto Clear=Color.CopyWithNewOpacity(0);
                TArray<FSlateGradientStop> Edge;
                Edge.Emplace(FVector2f(0,0),Clear);
                Edge.Emplace(FVector2f(Fade,0),Color);
                Edge.Emplace(FVector2f(Size.X-Fade,0),Color);
                Edge.Emplace(FVector2f(Size.X,0),Clear);
                auto Strip=Geo.ToPaintGeometry(FVector2f(Size.X,1.6f),FSlateLayoutTransform(FVector2f(0,I?Size.Y-2.2f:.6f)));
                FSlateDrawElement::MakeGradient(Out,Layer+2,Strip,MoveTemp(Edge),Orient_Vertical);
            }
            return Layer+2;
        }
    };
    static TSharedRef<SWidget> Window(TSharedRef<SWidget> Contents,FMargin Padding,bool IsLog=false)
    {
        auto Frame=SNew(SOverlay);
        Frame->AddSlot()[SNew(SClientPane,IsLog)];
        Frame->AddSlot().Padding(Padding)[Contents];
        return Frame;
    }
    static const FButtonStyle* Controls(bool Row=false,bool Selected=false)
    {
        static FButtonStyle Buttons=[](){
            auto B=Art(TEXT("buttonto"),64,20,.19f);
            B.SetUVRegion(FBox2f(FVector2f(0,.5f),FVector2f(1,.75f)));
            auto H=B,P=B;
            H.TintColor=FLinearColor(1.6f,1.6f,1.6f);
            P.TintColor=FLinearColor(.65f,.65f,.65f);
            return FButtonStyle().SetNormal(B).SetHovered(H).SetPressed(P);
        }();
        static FButtonStyle Lines=[](){
            FSlateBrush H=*FCoreStyle::Get().GetBrush("WhiteBrush");
            H.TintColor=FLinearColor(.5f,.7f,1,.22f);
            return FButtonStyle().SetNormal(FSlateNoResource()).SetHovered(H).SetPressed(H);
        }();
        static FButtonStyle Selection=[](){
            FSlateBrush B=*FCoreStyle::Get().GetBrush("WhiteBrush");
            B.TintColor=FLinearColor(.88f,.24f,.27f,.26f);
            return FButtonStyle().SetNormal(B).SetHovered(B).SetPressed(B);
        }();
        return Row?(Selected?&Selection:&Lines):&Buttons;
    }
    static const FEditableTextBoxStyle* InputStyle()
    {
        static FEditableTextBoxStyle Fields=[](){
            auto Style=FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
            auto Edge=Art(TEXT("itemslot"),32,32,.18f);
            return Style.SetBackgroundImageNormal(Edge).SetBackgroundImageFocused(Edge)
                .SetBackgroundImageHovered(Edge).SetForegroundColor(FLinearColor::White);
        }();
        return &Fields;
    }
    static const FProgressBarStyle* Gauge()
    {
        static FProgressBarStyle Style=[](){
            auto B=Art(TEXT("gauge"),64,8);
            B.SetUVRegion(FBox2f(FVector2f(.31f,.125f),FVector2f(1,.25f)));
            auto Dark=B;
            Dark.TintColor=FLinearColor(.19f,.19f,.25f);
            return FProgressBarStyle().SetBackgroundImage(Dark).SetFillImage(B);
        }();
        return &Style;
    }
    static FReply Submit(FString Action)
    {
        if (!Pending.IsEmpty()) return FReply::Handled();
        Pending.Add(Action);
        if (Action=="login" || Action=="register" || Action=="create")
        {
            Pending.Add(User->GetText().ToString());
            if (Pass)
            {
                Pending.Add(Pass->GetText().ToString());
                Pass->SetText(FText::GetEmpty());
            }
            else
            {
                for (auto Box : {Materials, WhiteMage, CraftKit})
                    Pending.Add(Box->IsChecked()?TEXT("1"):TEXT("0"));
            }
        }
        return FReply::Handled();
    }
    #include "ClientWidgets.inl"
    static TSharedRef<SWidget> Label(FString Text,int32 Size,FLinearColor Color,bool Bold=false)
    {
        bool ASCII=true;
        for(TCHAR Ch:Text) if(Ch>126) ASCII=false;
        if(ASCII && Text.Len()<512) return SNew(SClientText,Text,Size,Color,Bold && Size<=9);
        return SNew(STextBlock).Text(FText::FromString(Text)).ColorAndOpacity(Color).ShadowOffset(FVector2D(1,1)).ShadowColorAndOpacity(FLinearColor::Black)
        .Font(FCoreStyle::GetDefaultFontStyle(Bold?TEXT("Bold"):TEXT("Regular"),Size)).AutoWrapText(true);
    }
    static TSharedRef<SWidget> Button(FString Text,FString Action,bool Primary=false)
    {
        return SNew(SButton).ButtonStyle(Controls()).HAlign(HAlign_Center)
        .ContentPadding(FMargin(14,5)).OnClicked_Lambda([Action](){return Submit(Action);})
        [Label(Text,12,Primary?FLinearColor::White:Pale,true)];
    }
    struct FMessage
    {
        TSharedPtr<SWidget> Frame;
        TSharedPtr<SBox> Line;
        double Expiry=0;
        FString Last;
    };
    static FMessage Messages[3];
    static void Clear()
    {
        if (Root && GEngine && GEngine->GameViewport)
            GEngine->GameViewport->RemoveViewportWidgetContent(Root.ToSharedRef());
        Root.Reset(); User.Reset(); Pass.Reset(); Materials.Reset(); WhiteMage.Reset(); CraftKit.Reset(); Pending.Empty();
    }
}
class FRillLoginModule : public IModuleInterface
{
public:
    void ReleaseWidgets()
    {
        RillUI::Clear();
        RillUI::Hud.Reset();
        RillUI::Navigation.Reset();
        RillUI::NavigationFrame.Reset();
        for (auto& Message : RillUI::Messages) Message = {};
    }
    void StartupModule() override
    {
        FCoreDelegates::OnEnginePreExit.AddRaw(this,&FRillLoginModule::ReleaseWidgets);
    }
    void ShutdownModule() override
    {
        FCoreDelegates::OnEnginePreExit.RemoveAll(this);
        ReleaseWidgets();
    }
};
IMPLEMENT_MODULE(FRillLoginModule,RillLogin)

void URillLogin::Present(int32 Page,const FString& Message,const TArray<FString>& Names)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View || !View->GetWorld()) return;
    auto* PC=View->GetWorld()->GetFirstPlayerController();
    if (!PC) return;
    const FString Previous=(User && Pass && Page<2)?User->GetText().ToString():FString();
    Clear();
    auto Panel=SNew(SVerticalBox);
    auto Add=[&](TSharedRef<SWidget> Item,float Gap=10.f)
    {
        Panel->AddSlot().AutoHeight().Padding(0,Gap,0,0)[Item];
    };
    Add(Label(TEXT("R I L L     /     A I R S K Y B O A T"),10,Gold,true),0);
    Add(Label(Page==0?TEXT("Sign in"):Page==1?TEXT("Create account"):Page==2?TEXT("Select character"):
              Page==3?TEXT("New Hume"):TEXT("Local server"),24,FLinearColor::White,true));
    Add(Label(TEXT("Southern San d'Oria   /   This PC"),11,Pale),4);
    if (!Message.IsEmpty()) Add(Label(Message,11,Gold));
    if (Page==0 || Page==1 || Page==3)
    {
        Add(Label(Page==3?TEXT("Character name"):TEXT("Account name"),11,Pale,true),18);
        Add(SAssignNew(User,SEditableTextBox).Style(InputStyle()).Text(FText::FromString(Previous))
            .HintText(FText::FromString(Page==3?TEXT("Rowan"):TEXT("3-15 letters, digits or _")))
            .Font(FCoreStyle::GetDefaultFontStyle("Regular",14)).Padding(FMargin(10,8)),5);
        if (Page<2)
        {
            Add(Label(TEXT("Password"),11,Pale,true));
            Add(SAssignNew(Pass,SEditableTextBox).Style(InputStyle()).IsPassword(true).AllowContextMenu(false)
                .Font(FCoreStyle::GetDefaultFontStyle("Regular",14)).Padding(FMargin(10,8))
                .OnTextCommitted_Lambda([Page](const FText&,ETextCommit::Type How){
                    if (How==ETextCommit::OnEnter) Submit(Page?TEXT("register"):TEXT("login"));
                }),5);
            if (Page) Add(Label(TEXT("Use a unique local password, 8-31 printable ASCII characters without spaces."),10,Pale));
            Add(Button(Page?TEXT("Create and sign in"):TEXT("Sign in"),Page?TEXT("register"):TEXT("login"),true),18);
            Add(Button(Page?TEXT("Back to sign in"):TEXT("Create account"),Page?TEXT("back"):TEXT("signup")));
        }
        else
        {
            Add(Label(TEXT("Male Hume   /   Warrior by default\nUse 3-14 letters, starting with one capital."),11,Pale));
            Add(SAssignNew(WhiteMage,SCheckBox)[Label(TEXT("  Start as a White Mage with Cure"),11,Pale)]);
            Add(SAssignNew(CraftKit,SCheckBox)[Label(TEXT("  Include a wind crystal and arrowwood log"),11,Pale)]);
            Add(SAssignNew(Materials,SCheckBox)[Label(TEXT("  Include flint stones and sheepskins"),11,Pale)]);
            Add(Button(TEXT("Create character"),TEXT("create"),true),18);
            Add(Button(TEXT("Back to characters"),TEXT("roster")));
        }
    }
    if (Page==2)
    {
        if (Names.IsEmpty()) Add(Label(TEXT("Create your first Hume to begin."),12,Pale));
        else
        {
            Add(Label(TEXT("Choose a Hume to enter the world"),11,Pale),18);
            auto List=SNew(SScrollBox);
            for (int32 i=0;i<Names.Num();++i)
                List->AddSlot().Padding(0,2)[Button(Names[i],FString::FromInt(i),true)];
            Add(SNew(SBox).MaxDesiredHeight(200)[List]);
        }
        Add(Button(TEXT("+   New character"),TEXT("new")));
        Add(Button(TEXT("Sign out"),TEXT("back")));
    }
    if (Page==5) Add(Button(TEXT("Retry"),TEXT("retry"),true));
    Add(Button(TEXT("Exit game"),TEXT("exit")),18);
    const FSlateBrush* White=FCoreStyle::Get().GetBrush("WhiteBrush");
    Root=SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(.005f,.014f,.025f,.34f))
        .HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(FMargin(55,12))
        [SNew(SBox).WidthOverride(395)
            [Window(Panel,FMargin(26,20))]];
    View->AddViewportWidgetContent(Root.ToSharedRef(),5000);
    FInputModeUIOnly Mode;
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    if (User) Mode.SetWidgetToFocus(User);
    PC->SetInputMode(Mode);
    PC->bShowMouseCursor=true;
}
TArray<FString> URillLogin::Consume()
{
    return MoveTemp(RillUI::Pending);
}
void URillLogin::SayInput(const FString& Initial, const FString& Prompt)
{
    using namespace RillUI;
    Clear();
    UGameViewportClient* View=GEngine->GameViewport;
    auto* PC=View ? View->GetWorld()->GetFirstPlayerController() : nullptr;
    if (!PC) { Pending.Add(TEXT("Close")); return; }
    Root=SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
        .VAlign(VAlign_Bottom).Padding(FMargin(20,0,240,20))
        [SAssignNew(User,SEditableTextBox).Style(InputStyle())
         .Text(FText::FromString(Initial)).HintText(FText::FromString(Prompt))
         .RevertTextOnEscape(false)
         .OnKeyDownHandler_Lambda([](const FGeometry&,const FKeyEvent& Key){
             if(Key.GetKey()!=EKeys::Escape) return FReply::Unhandled();
             Pending.Add(TEXT("Close"));
             return FReply::Handled();
         })
         .OnTextCommitted_Lambda([](const FText& Value,ETextCommit::Type How){
             if (How==ETextCommit::OnEnter)
             {
                 Pending.Add(TEXT("say"));
                 Pending.Add(Value.ToString().Left(120));
             }
             else Pending.Add(TEXT("Close"));
         })];
    View->AddViewportWidgetContent(Root.ToSharedRef(),5000);
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(User);
    PC->SetInputMode(Mode);
}
void URillLogin::Dismiss()
{
    RillUI::Clear();
    if (UGameViewportClient* View=GEngine->GameViewport)
        if (auto* PC=View->GetWorld()->GetFirstPlayerController())
        {
            PC->bShowMouseCursor=false;
            PC->SetInputMode(FInputModeGameOnly());
        }
}

void URillLogin::FieldEffect(const FString& Clip,float Seconds,FVector Target,bool HasTarget)
{
    if(Clip!=RillUI::EffectClip || Seconds>RillUI::EffectRemaining)
        RillUI::EffectDuration=Seconds;
    RillUI::EffectTarget=Target;
    RillUI::EffectTargeted=HasTarget;
    RillUI::EffectClip=Clip;
    RillUI::EffectRemaining=Seconds;
}

void URillLogin::Navigate(int32 Zone,float Zoom,FVector2D Center,const TArray<FVector>& Points,const FString& Clock,float Yaw)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if(!View) return;
    static FString Previous;
    static int Bearing=-1;
    int Degrees=FMath::RoundToInt(Yaw);
    if(!NavigationFrame || Clock!=Previous || Degrees!=Bearing)
    {
        Previous=Clock;
        Bearing=Degrees;
        if(NavigationFrame) View->RemoveViewportWidgetContent(NavigationFrame.ToSharedRef());
        auto Frame=SNew(SOverlay);
        Frame->AddSlot()[SAssignNew(Navigation,SNavigation)];
        Frame->AddSlot().HAlign(HAlign_Left).VAlign(Zoom>0?VAlign_Top:VAlign_Bottom).Padding(Zoom>0?16:26,Zoom>0?48:0,0,Zoom>0?0:151)[Label(Clock,10,Pale)];
        if(Zoom==0 && !Clock.IsEmpty())
        {
            for(int I=0;I<4;++I)
            {
                float Angle=FMath::DegreesToRadians(Yaw-I*90.f);
                Frame->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Bottom)
                    .Padding(82+44*FMath::Sin(Angle),0,0,185+20*FMath::Cos(Angle))
                    [Label(FString::Chr(TEXT("ENWS")[I]),10,I==1?FLinearColor(1,.3,.3):Pale)];
            }
        }
        NavigationFrame=Frame;
        Frame->SetVisibility(EVisibility::HitTestInvisible);
        View->AddViewportWidgetContent(Frame,170);
    }
    Navigation->ShowDial=Zoom==0 && !Clock.IsEmpty();
    Navigation->Zone=Zone;
    if(Zoom>0) Navigation->SelectPage(Zone);
    Navigation->Zoom=Zoom;
    Navigation->Center=FVector2f(Center);
    Navigation->Points=Points;
    Navigation->Invalidate(EInvalidateWidgetReason::Paint);
}

void URillLogin::Vitals(const FString& Name, const TArray<int32>& Values, const TArray<FString>& Allies, const TArray<int32>& Health)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View) return;
    if (Hud) View->RemoveViewportWidgetContent(Hud.ToSharedRef());
    Hud.Reset();
    if (Values.Num()!=8) return;
    auto Bars=SNew(SVerticalBox);
    Bars->AddSlot().AutoHeight().HAlign(HAlign_Center)[Label(Allies.Num()?TEXT("Party"):TEXT("Solo"),9,Pale,true)];
    auto Line=SNew(SHorizontalBox);
    Line->AddSlot().FillWidth(1)[Label(Name.Left(9),10,Pale)];
    Line->AddSlot().AutoWidth()[Label(FString::FromInt(Values[0]),10,FLinearColor::White)];
    Bars->AddSlot().AutoHeight()[Line];
    for(int I=0;I<2;++I)
    {
        const float Amount=Values[2*I+1]>0?FMath::Clamp(float(Values[2*I])/Values[2*I+1],0.f,1.f):0.f;
        Bars->AddSlot().AutoHeight().Padding(I?36:20,0,4,0)
            [SNew(SBox).HeightOverride(6)[SNew(SProgressBar).Style(Gauge()).Percent(Amount)
                .FillColorAndOpacity(I?FLinearColor(.24f,.62f,1.f):FLinearColor(1,.3f,.3f))]];
    }
    if(Values[4]>0) Bars->AddSlot().AutoHeight()[Label(FString::Printf(TEXT("TP  %d"),Values[4]),9,Gold)];
    for(int32 Index=0;Index<Allies.Num() && Index*2+1<Health.Num();++Index)
    {
        const int32 HP=Health[Index*2];
        const float Ratio=FMath::Clamp(float(HP)/FMath::Max(1,Health[Index*2+1]),0.f,1.f);
        auto Member=SNew(SHorizontalBox);
        Member->AddSlot().FillWidth(1)[Label(Allies[Index].Left(9),10,Pale)];
        Member->AddSlot().AutoWidth()[Label(FString::FromInt(HP),10,Ratio<.25f?Gold:Pale)];
        Bars->AddSlot().AutoHeight().Padding(0,2,0,0)[Member];
        Bars->AddSlot().AutoHeight().Padding(20,0,4,0)
            [SNew(SBox).HeightOverride(6)[SNew(SProgressBar).Style(Gauge()).Percent(Ratio)
                .FillColorAndOpacity(FLinearColor(1,.3f,.3f))]];
    }
    auto Log=SNew(SHorizontalBox)
        +SHorizontalBox::Slot().FillWidth(.376f)[Window(SNew(SBox).HAlign(HAlign_Right)[SNew(SBox).WidthOverride(108)[Label(TEXT("Window 1-Say"),9,Pale,true)]],FMargin(8,0),true)]
        +SHorizontalBox::Slot().FillWidth(.624f)[Window(SNew(SBox).HAlign(HAlign_Right)[SNew(SBox).WidthOverride(90)[Label(TEXT("Window 2"),9,Pale,true)]],FMargin(8,0),true)];
    auto Bottom=SNew(SOverlay);
    Bottom->AddSlot().VAlign(VAlign_Bottom).Padding(16,0,187,16)[SNew(SBox).HeightOverride(133)[Log]];
    auto Solo=SNew(SBox).Visibility(EVisibility::HitTestInvisible).HAlign(HAlign_Right).VAlign(VAlign_Bottom)
        .Padding(FMargin(16))[SNew(SBox).WidthOverride(112)
        [Window(Bars,FMargin(5,1))]];
    Bottom->AddSlot()[Solo];
    // Keep the conversation in the HUD layout when opening a menu or replacing vitals.
    auto& Chat=Messages[0];
    if(Chat.Frame) View->RemoveViewportWidgetContent(Chat.Frame.ToSharedRef());
    Chat.Frame.Reset();
    auto History=SAssignNew(Chat.Line,SBox);
    History->SetContent(Label(Chat.Last,12,FLinearColor::White));
    auto Row=SNew(SHorizontalBox)
        +SHorizontalBox::Slot().FillWidth(.376f)[History]
        +SHorizontalBox::Slot().FillWidth(.624f)[SNullWidget::NullWidget];
    Bottom->AddSlot().VAlign(VAlign_Bottom).Padding(21,0,187,19)[Row];
    Hud=Bottom;
    Hud->SetVisibility(EVisibility::HitTestInvisible);
    View->AddViewportWidgetContent(Hud.ToSharedRef(),180);
}

void URillLogin::CharacterPanel(const FString& Title, const FString& Heading, const TArray<FString>& Rows,
                                int32 Selected, const TArray<FString>& Info, const FString& Footer, const FString& Action, const FString& Help, const TArray<int32>& Ids, const TArray<int32>& GearIds, const TArray<FString>& Slots, int32 Focus)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View || !View->GetWorld()) return;
    auto* PC=View->GetWorld()->GetFirstPlayerController();
    if (!PC) return;
    Clear();
    auto Icon=[](int Id,int Size)->TSharedRef<SWidget>{
        static TMap<int,FSlateBrush> Sheets;
        static TMap<int,TSharedPtr<FSlateBrush>> Tiles;
        if (!Tiles.Contains(Id))
        {
            if(Id<0 && Id>=-64)
            {
                static TStrongObjectPtr<UTexture2D> Sheet;
                if(!Sheet.IsValid())
                {
                    const auto File=FPaths::ProjectSavedDir()/TEXT("ActionIcons.png");
                    if(FPaths::FileExists(File)) Sheet.Reset(FImageUtils::ImportFileAsTexture2D(File));
                }
                if(!Sheet.IsValid()) return SNew(SBox).WidthOverride(Size).HeightOverride(Size);
                const int Cell=-Id-1;
                auto Tile=MakeShared<FSlateBrush>();
                Tile->SetResourceObject(Sheet.Get());
                Tile->DrawAs=ESlateBrushDrawType::Image;
                Tile->ImageSize=FVector2f(32,32);
                const FVector2f UV((Cell%8)/8.f,(Cell/8)/8.f);
                Tile->SetUVRegion(FBox2f(UV+FVector2f(.002f,.002f),UV+FVector2f(.123f,.123f)));
                Tiles.Add(Id,Tile);
                return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[SNew(SImage).Image(Tiles[Id].Get())];
            }
            // Tables are indexed by item ID. Each sheet has 32 square tiles
            // per row, so its pixel height also equals its item capacity.
            struct FItemSheet { int Base,Height; bool Local; };
            static constexpr FItemSheet Ranges[]={
                {0,4096,false},{4096,4096,false},{8192,512,true},{8704,1536,true},
                {10240,6144,false},{16384,6656,false},{23040,5632,true},{29696,1024,true}
            };
            const auto* Range=Algo::FindByPredicate(Ranges,[Id](const FItemSheet& R){
                return Id>0 && Id>=R.Base && Id<R.Base+R.Height;
            });
            if(!Range) return SNew(SBox).WidthOverride(Size).HeightOverride(Size);
            const int Base=Range->Base,Height=Range->Height;
            if (!Sheets.Contains(Base))
            {
                const FString Name=FString::Printf(TEXT("Icons%d"),Base);
                if(Range->Local && !FPaths::FileExists(FPaths::ProjectSavedDir()/(Name+TEXT(".png"))))
                    return SNew(SBox).WidthOverride(Size).HeightOverride(Size);
                Sheets.Add(Base,Art(*Name,1024,Height,0,Range->Local));
            }
            auto Tile=MakeShared<FSlateBrush>(Sheets[Base]);
            int N=Id-Base;
            FVector2f UV((N%32)/32.f,(N/32)*32.f/Height);
            Tile->SetUVRegion(FBox2f(UV,UV+FVector2f(1.f/32,32.f/Height)));
            Tiles.Add(Id,Tile);
        }
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[SNew(SImage).Image(Tiles[Id].Get())];
    };
    static FSlateBrush Cursor=[](){
        auto B=Art(TEXT("anc"),17,20);
        B.SetUVRegion(FBox2f(FVector2f(.21f,0),FVector2f(.5f,.32f)));
        return B;
    }();
    auto Arrow=[](bool Active){
        return SNew(SImage).Image(&Cursor).Visibility(Active?EVisibility::HitTestInvisible:EVisibility::Hidden);
    };
    auto Screen=SNew(SOverlay);
    const bool ActionList=Action==TEXT("select");
    auto Panel=[&](TSharedRef<SWidget> W,float X,float Y,float Width,bool Right=false,bool Bottom=false){
        Screen->AddSlot().HAlign(Right?HAlign_Right:HAlign_Left).VAlign(Bottom?VAlign_Bottom:VAlign_Top)
        .Padding(FMargin(Right?0:X,Bottom?0:Y,Right?X:0,Bottom?Y:0))
        [SNew(SBox).WidthOverride(Width).MinDesiredHeight(!Bottom && Y==16?31.f:0.f)
            [Window(W,FMargin(ActionList && Bottom && !Right?1:6,!Bottom && Y==16?7:5))]];
    };
    const bool Storage=Heading==TEXT("Storage");
    const bool Target=Heading==TEXT("Target");
    const bool Commands=Heading==TEXT("Linkshell") || Heading==TEXT("Bazaar") || Heading==TEXT("Party") || Heading==TEXT("Help Desk") || Heading==TEXT("Zones") || Heading==TEXT("Search") || Heading==TEXT("Macros") || Heading==TEXT("Trade") || Heading==TEXT("Synthesis") || Target || Heading==TEXT("Magic") || Heading==TEXT("Config") || Heading==TEXT("Commands") || Heading==TEXT("Status") || Heading==TEXT("Quests") || Heading==TEXT("Key Items") || Heading==TEXT("Abilities") || Heading==TEXT("Map") || Heading==TEXT("Missions") || Heading==TEXT("View House");
    const bool Gear=Heading==TEXT("Equipment"), Items=Heading==TEXT("Items");
    Screen->AddSlot().VAlign(VAlign_Top).Padding(130,16,130,0)
        [SNew(SBox).HeightOverride(31)[Window(Label(Help,12,FLinearColor::White),FMargin(6,9,6,5))]];
    Screen->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,13,175,0)
        [Label(TEXT("Help"),9,Pale,true)];
    Panel(SNew(SBox).HAlign(HAlign_Center)[Label(Selected<0 && !Gear && !Storage && !Items?TEXT("Offline"):TEXT("LAN"),10,Pale)],16,16,112,true);
    Screen->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,13,46,0)
        [Label(TEXT("Network"),9,Pale,true)];
    auto CountedIcon=[&](int Index,int Size)->TSharedRef<SWidget>{
        auto Box=SNew(SOverlay);
        if(Items || Storage)
        {
            static auto Tile=Art(TEXT("itemslot"),32,32,.18f);
            Box->AddSlot()[SNew(SImage).Image(&Tile).ColorAndOpacity(FLinearColor(1,1,1,.76f))];
        }
        Box->AddSlot()[Icon(Ids.IsValidIndex(Index)?Ids[Index]:0,Size)];
        if((Items || Storage) && Index==Selected)
        {
            static auto Outline=Art(TEXT("corner"),32,32,.2f);
            Box->AddSlot().Padding(-1)[SNew(SImage).Image(&Outline).ColorAndOpacity(FLinearColor(1,.5f,.1f))];
        }
        if((Items || Storage) && Slots.IsValidIndex(Index) && !Slots[Index].IsEmpty())
            Box->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Bottom)[Label(Slots[Index],9,FLinearColor::White)];
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[Box];
    };
    if(Items || Storage)
    {
        FString Count=Items?Title:Footer;
        if(Storage)
        {
            FString L,R;
            if(Footer.Split(TEXT("    "),&L,&R)) Count=Focus==0?L:R;
        }
        FString Used,Capacity;
        Count.Split(TEXT("/"),&Used,&Capacity);
        Screen->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(16,16,0,0)
            [SNew(SBox).WidthOverride(112).HeightOverride(31)
                [Window(SNew(SOverlay)
                    +SOverlay::Slot().VAlign(VAlign_Center).Padding(5,2,0,0)[Label(Items || Focus==1?TEXT("Items"):Title,12,FLinearColor::White)]
                    +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,3,14,0)[Label(Used,10,Pale)]
                    +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(0,0,11,0)[Label(TEXT("/"),10,Pale)]
                    +SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0,0,1,4)[Label(Capacity,10,Pale)],FMargin(0))]];
    }
    else if (Heading!=TEXT("Status"))
        Panel(Label(Target?TEXT("Commands"):Heading,12,Pale,true),16,16,112);
    if (Gear || Heading==TEXT("Status"))
        Panel(Label(Title,10,Pale),16,Gear?48:16,112);
    if (Commands)
    {
        auto Buttons=SNew(SVerticalBox);
        if(!Target && !ActionList && Heading!=TEXT("View House")) Buttons->AddSlot().AutoHeight().HAlign(HAlign_Center)[Label(Heading,9,Pale,true)];
        for(int i=0;i<Rows.Num();++i)
        {
            bool Active=i==Selected;
            if(ActionList)
            {
                Buttons->AddSlot().AutoHeight()[SNew(SBox).HeightOverride(16)
                    [SNew(SHorizontalBox)
                    +SHorizontalBox::Slot().AutoWidth()[Arrow(Active)]
                    +SHorizontalBox::Slot().AutoWidth()[Icon(Ids.IsValidIndex(i)?Ids[i]:0,Ids.IsValidIndex(i)?16:0)]
                    +SHorizontalBox::Slot().FillWidth(1)[SNew(SButton).ButtonStyle(Controls(true,Active)).ContentPadding(FMargin(2,0))
                        .OnClicked_Lambda([i](){return Submit(FString::Printf(TEXT("cmd%d"),i));})
                        [Label(Rows[i],11,Active?Gold:FLinearColor::White)]]]];
                continue;
            }
            Buttons->AddSlot().AutoHeight()[SNew(SBox).HeightOverride(16)
                [SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth()[Arrow(Active)]
                +SHorizontalBox::Slot().FillWidth(1)[SNew(SButton).ButtonStyle(Controls()).ContentPadding(FMargin(4,0))
                    .ButtonColorAndOpacity(Active?FLinearColor(.21f,.14f,.09f):FLinearColor(.46f,.53f,1))
                    .OnClicked_Lambda([i](){return Submit(FString::Printf(TEXT("cmd%d"),i));})
                    [Label(Rows[i],10,Active?FLinearColor(1,.45f,.09f):FLinearColor::White)]]]];
        }
        if(Heading==TEXT("Bazaar")) Panel(SNew(SBox).MinDesiredHeight(181)[Buttons],16,48,184);
        else if(ActionList) Panel(SNew(SBox).MinDesiredHeight(190)[Buttons],16,151,182,false,true);
        else if(Target) Panel(Buttons,16,151,112,false,true);
        else if(Heading==TEXT("View House"))
            Screen->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,48,16,0)
                [SNew(SBox).WidthOverride(112)[Window(Buttons,FMargin(-1,6,7,4))]];
        else Panel(Buttons,16,48,112,true);
        if(Heading==TEXT("Status") && Info.Num()>8 && Selected>=1 && Selected<=5)
        {
            int Split=(Info.Num()+1)/2;
            for(int Column=0;Column<2;++Column)
            {
                auto Skills=SNew(SVerticalBox);
                for(int J=Column*Split;J<FMath::Min((Column+1)*Split,Info.Num());++J)
                    Skills->AddSlot().AutoHeight().Padding(3,2)[Label(Info[J],12,Pale)];
                Panel(Skills,130+Column*195,48,194);
            }
        }
        else if(ActionList && (Heading==TEXT("Magic") || Heading==TEXT("Abilities")))
        {
            if(Info.Num()>1) Panel(Label(Info[1],10,Pale),16,151,112,true,true);
        }
        else if (Info.Num()) Panel(Label(FString::Join(Info,TEXT("\n")),11,Pale),Heading==TEXT("Bazaar")?202:130,48,Heading==TEXT("Party")?350:260);
    }
    if (Gear && GearIds.Num()==16)
    {
        auto Grid=SNew(SVerticalBox);
        static FSlateBrush Slot=Art(TEXT("itemslot"),32,32);
        for(int r=0;r<4;r++)
        {
            auto Line=SNew(SHorizontalBox);
            for(int col=0;col<4;col++)
            {
                int i=r*4+col;
                const bool Active=i==Focus;
                Line->AddSlot().AutoWidth()[SNew(SBox).WidthOverride(35).HeightOverride(35)
                [SNew(SButton).ButtonStyle(Controls(true)).ContentPadding(0)
                .OnClicked_Lambda([i](){return Submit(FString::Printf(TEXT("slot%d"),i));})
                [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                .BorderBackgroundColor(Active?Gold:FLinearColor(.08,.09,.22)).Padding(2)
                [SNew(SBorder).BorderImage(&Slot).Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)
                [GearIds[i]?Icon(GearIds[i],31):StaticCastSharedRef<SWidget>(Label(Slots[i],8,Pale,true))]]]]];
            }
            Grid->AddSlot().AutoHeight().HAlign(HAlign_Center)[Line];
        }
        Grid->AddSlot().AutoHeight().Padding(0,4)[Label(Footer,10,Pale)];
        Panel(SNew(SBox).HeightOverride(181)[Grid],130,48,184);
    }
    if(Items || Storage)
    {
        // Inventory and storage carry a (total, first visible) pair per
        // column and the selected item's DAT flags after those pairs.
        const int Columns=Storage?2:1;
        for(int Side=0;Side<Columns;++Side)
        {
            const float X=16+185*Side;
            const int First=10*Side;
            auto List=SNew(SVerticalBox);
            for(int J=0;J<10;++J)
            {
                const int I=First+J;
                if(!Rows.IsValidIndex(I) || !Ids.IsValidIndex(I) || !Ids[I]) continue;
                const FString Key=Storage?FString::Printf(TEXT("bag%d%d"),Side,J):FString::FromInt(J);
                auto Color=Items?FLinearColor(1,1,.5f):Side==Focus?FLinearColor::White:FLinearColor(.43f,.43f,.49f);
                List->AddSlot().AutoHeight()[SNew(SBox).HeightOverride(18)
                    [SNew(SButton).ButtonStyle(Controls(true,I==Selected)).ContentPadding(0)
                        .OnClicked_Lambda([Key](){return Submit(Key);})
                        [SNew(SHorizontalBox)
                            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[CountedIcon(I,16)]
                            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(2,3,0,0)[Label(Rows[I],12,Color)]]]];
            }
            Screen->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(X,48,0,0)
                [SNew(SBox).WidthOverride(183).HeightOverride(190)[Window(List,FMargin(3,4,8,6))]];
            int Total=GearIds.IsValidIndex(2*Side)?GearIds[2*Side]:0;
            int Offset=GearIds.IsValidIndex(2*Side+1)?GearIds[2*Side+1]:0;
            if(Total>10)
            {
                const float Thumb=1800.f/Total;
                const float Top=FMath::Min(180.f-Thumb,180.f*Offset/Total);
                auto Rail=SNew(SOverlay);
                const auto* White=FCoreStyle::Get().GetBrush("WhiteBrush");
                Rail->AddSlot()[SNew(SImage).Image(White).ColorAndOpacity(FLinearColor(.32f,.40f,.76f,.48f))];
                Rail->AddSlot().VAlign(VAlign_Top).Padding(0,Top,0,0)
                    [SNew(SBox).HeightOverride(Thumb)[SNew(SImage).Image(White).ColorAndOpacity(FLinearColor(1,.78f,.85f))]];
                auto Pages=SNew(SVerticalBox);
                for(int Dir=0;Dir<2;++Dir)
                {
                    const FString Key=Storage?(FString(Dir?TEXT("bagDown"):TEXT("bagUp"))+FString::FromInt(Side)):FString(Dir?TEXT("PageDown"):TEXT("PageUp"));
                    Pages->AddSlot().FillHeight(1)[SNew(SButton).ButtonStyle(Controls(true)).ContentPadding(0)
                        .OnClicked_Lambda([Key](){return Submit(Key);})];
                }
                Rail->AddSlot()[Pages];
                Screen->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(X+177,52,0,0)
                    [SNew(SBox).WidthOverride(6).HeightOverride(180)[Rail]];
            }
            if(Selected>=First && Selected<First+10)
                Screen->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(X-13,52+18*(Selected-First),0,0)[Arrow(true)];
        }
        if(!Info.IsEmpty())
        {
            int Flags=GearIds.IsValidIndex(2*Columns)?GearIds[2*Columns]:0;
            auto Detail=SNew(SVerticalBox);
            for(int I=0;I<Info.Num();++I)
            {
                // Preserve the supplied line breaks. Split overlong job lists
                // at a slash before reaching the right edge of the window.
                FString Line=Info[I];
                do
                {
                    const int Limit=I==0 && (Flags&0xc000)?32:37;
                    int End=FMath::Min(Line.Len(),Limit);
                    if(End<Line.Len())
                    {
                        int Break=End;
                        while(Break>0 && Line[Break-1]!=' ' && Line[Break-1]!='/') --Break;
                        if(Break>0) End=Break;
                    }
                    Detail->AddSlot().AutoHeight()[Label(Line.Left(End),12,I==0 && (Flags&0x800)?FLinearColor(.60f,1,.5f):FLinearColor::White)];
                    Line=Line.Mid(End).TrimStart();
                } while(!Line.IsEmpty());
            }
            auto Content=SNew(SOverlay);
            Content->AddSlot()[SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(2,7,11,0)
                    [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(.45f,.45f,.45f,.65f)).Padding(0)
                        [Icon(Ids.IsValidIndex(Selected)?Ids[Selected]:0,32)]]
                +SHorizontalBox::Slot().FillWidth(1)[Detail]];
            if((Flags&0xc000) && FPaths::FileExists(FPaths::ProjectSavedDir()/TEXT("ItemBadges.png")))
            {
                static const auto Badges=[](){
                    TArray<FSlateBrush> UVs;
                    for(int I=0;I<2;++I)
                    {
                        auto Badge=I?UVs[0]:Art(TEXT("ItemBadges"),32,32,0,true);
                        FVector2f Corner=I?FVector2f(0,.5f):FVector2f(.5f,0);
                        Badge.SetUVRegion(FBox2f(Corner,Corner+FVector2f(.5f,.5f)));
                        UVs.Add(Badge);
                    }
                    return UVs;
                }();
                for(int I=0;I<2;++I)
                    if(Flags & (0x8000>>I))
                        Content->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,0,!I && (Flags&0x4000)?30:14,0)
                            [SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(&Badges[I])]];
            }
            if(Items) Panel(SNew(SBox).MinDesiredHeight(46)[Content],16,152,366,false,true);
            else Panel(Content,16,240,366);
        }
    }
    if (!Commands)
    {
        if(!Storage && !Items)
        {
        auto List=SNew(SVerticalBox);
        if(Gear) List->AddSlot().AutoHeight()[Label(TEXT("Storage Options"),11,Pale,true)];
        for(int i=0;i<Rows.Num();i++)
        {
            bool Active=i==Selected;
            List->AddSlot().AutoHeight()[SNew(SButton).ButtonStyle(Controls(true,Active)).ContentPadding(0)
            .OnClicked_Lambda([i](){return Submit(FString::FromInt(i));})
            [SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth()[Arrow(Active)]
            +SHorizontalBox::Slot().AutoWidth()[CountedIcon(i,17)]
            +SHorizontalBox::Slot().FillWidth(1).Padding(3,0)[Label(Rows[i],11,Active?Gold:Items?FLinearColor(1,1,.5):Pale)]]];
        }

        Panel(SNew(SBox).MinDesiredHeight(181)[List],Gear?315:16,48,185);
        auto Detail=SNew(SVerticalBox);
        for(int i=0;i<Info.Num();++i) Detail->AddSlot().AutoHeight()[Label(Info[i],11,i==0?FLinearColor(.6,1,.5):FLinearColor::White)];
        const int Item=Ids.IsValidIndex(Selected)?Ids[Selected]:GearIds.IsValidIndex(Focus)?GearIds[Focus]:0;
        Panel(SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(3,4,10,0)[Icon(Item,32)]
            +SHorizontalBox::Slot().FillWidth(1)[Detail],Gear?130:16,Gear?243:155,370,false,Items);
        }
        auto Options=SNew(SVerticalBox);
        auto AddOption=[&](FString Caption,FString Key){
            Options->AddSlot().AutoHeight().Padding(Items || Storage?10:0,0,0,0)
                [SNew(SBox).HeightOverride(16)[SNew(SButton).ButtonStyle(Controls())
                    .ButtonColorAndOpacity(FLinearColor(.46f,.53f,1)).ContentPadding(FMargin(6,0))
                    .OnClicked_Lambda([Key](){return Submit(Key);})[Label(Caption,10,FLinearColor::White)]]];
        };
        if(Items || Storage)
        {
            if(Action!=TEXT("Confirm") && Action!=TEXT("Move"))
            {
                Options->AddSlot().AutoHeight()[Label(TEXT("+ :Sort"),10,Pale)];
                AddOption(TEXT("Auto"),TEXT("Auto"));
                AddOption(TEXT("Manual"),TEXT("Manual"));
                if(Items) AddOption(TEXT("Recycle Bin"),TEXT("Recycle"));
                if(Storage) AddOption(TEXT("Switch"),TEXT("Switch"));
            }
            if(!Action.IsEmpty() && Action!=TEXT("Store") && Action!=TEXT("Retrieve")) AddOption(Action,TEXT("Apply"));
            Screen->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,48,16,0)
                [SNew(SBox).WidthOverride(112)[Window(Options,FMargin(6,9,7,7))]];
            Screen->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(0,44,49,0)
                [Label(TEXT("Options"),9,Pale,true)];
        }
        else
        {
            Options->AddSlot().AutoHeight()[Label(TEXT("Options"),10,Pale)];
            if(!Action.IsEmpty()) AddOption(Action,TEXT("Apply"));
            if(Focus<0)
            {
                AddOption(TEXT("Previous"),TEXT("Prev"));
                AddOption(TEXT("Next"),TEXT("Next"));
            }
            AddOption(TEXT("Back"),TEXT("Q"));
            Panel(Options,16,48,112,true);
        }
    }
    Root=Screen;
    View->AddViewportWidgetContent(Root.ToSharedRef(),5000);
    FInputModeGameAndUI Mode;
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    Mode.SetHideCursorDuringCapture(false);
    PC->SetInputMode(Mode);
    PC->bShowMouseCursor=true;
}

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

void URillLogin::PlayerView(APawn* Pawn, const FString& Name)
{
    if (!IsValid(Pawn)) return;
    auto* PC=Cast<APlayerController>(Pawn->GetController());
    if (!PC || !PC->PlayerCameraManager) return;
    using namespace RillUI;
    if(Player.Get()==Pawn) return;
    Player=Pawn;
    PlayerName=Name;
    Labels.Reset();
    for(TActorIterator<ATextRenderActor> It(Pawn->GetWorld());It;++It)
    {
        for(auto& Tag:It->Tags)
        {
            if(!Tag.ToString().StartsWith(TEXT("Name"))) continue;
            auto* Text=It->FindComponentByClass<UTextRenderComponent>();
            if(Text)
            {
                Text->SetVisibility(false);
                Labels.Add(Text);
            }
            break;
        }
    }
    if(auto* Arm=Pawn->FindComponentByClass<USpringArmComponent>())
    {
        Arm->TargetArmLength=1040.f;
        Arm->TargetOffset.Z=169.f;
    }
}

void URillLogin::Outfit(USkeletalMeshComponent* Driver, const TArray<USkeletalMesh*>& Pieces)
{
    if (!IsValid(Driver) || !Driver->GetOwner() || Pieces.Num()!=9) return;
    AActor* Owner=Driver->GetOwner();
    // Keep the animation blueprint on its original skeleton. One follower per visual slot.
    Driver->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    Driver->SetHiddenInGame(true,false);
    for (int32 Index=0;Index<Pieces.Num();++Index)
    {
        FName Tag(*FString::Printf(TEXT("RillWear%d"),Index));
        auto* Part=Owner->FindComponentByTag<USkeletalMeshComponent>(Tag);
        if (!Pieces[Index])
        {
            if (Part) Part->DestroyComponent();
            continue;
        }
        if (Part && Part->GetSkeletalMeshAsset()==Pieces[Index]) continue;
        if (!Part)
        {
            Part=NewObject<USkeletalMeshComponent>(Owner,NAME_None,RF_Transient);
            Part->ComponentTags.Add(Tag);
            Part->SetupAttachment(Driver);
            Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Part->SetGenerateOverlapEvents(false);
            Part->SetCanEverAffectNavigation(false);
            Part->bUseAttachParentBound=false;
            Part->RegisterComponent();
        }
        Part->SetSkeletalMesh(Pieces[Index]);
        Part->SetLeaderPoseComponent(Driver,true,false);
        Part->SetHiddenInGame(false);
    }
}

void URillLogin::MessageLine(int32 Channel,const FString& Text)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View || Channel<0 || Channel>2) return;
    auto& Entry=Messages[Channel];
    if (!Entry.Frame && !(Channel==0 && Hud && Entry.Line))
    {
        auto Line=SAssignNew(Entry.Line,SBox);
        auto Half=SNew(SHorizontalBox);
        if(Channel!=0) Half->AddSlot().FillWidth(.376f)[SNullWidget::NullWidget];
        Half->AddSlot().FillWidth(Channel==0?.376f:.624f)[Line];
        if(Channel==0) Half->AddSlot().FillWidth(.624f)[SNullWidget::NullWidget];
        Entry.Frame=SNew(SBox).HAlign(HAlign_Fill)
            .VAlign(VAlign_Bottom)
            .Padding(FMargin(21,0,192,Channel==2?62:19))
            .Visibility_Lambda([Channel](){return FPlatformTime::Seconds()<Messages[Channel].Expiry?
                EVisibility::HitTestInvisible:EVisibility::Collapsed;})
            [Half];
        View->AddViewportWidgetContent(Entry.Frame.ToSharedRef(),190);
    }
    Entry.Expiry=Text.IsEmpty()?0:FPlatformTime::Seconds()+.25;
    if (Text!=Entry.Last)
    {
        Entry.Line->SetContent(Label(Text,12,FLinearColor::White));
        Entry.Last=Text;
    }
}
