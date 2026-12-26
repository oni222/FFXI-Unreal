#include "RillLogin.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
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
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Notifications/SProgressBar.h"


namespace RillUI
{
    static TSharedPtr<SWidget> Root, Hud;
    static TSharedPtr<SEditableTextBox> User, Pass;
    static TSharedPtr<SCheckBox> Materials;
    static TArray<FString> Pending;
    static const FLinearColor Gold(.97f,.72f,.35f), Pale(.77f,.87f,.93f);
    static FSlateBrush Art(const TCHAR* Name,int W,int H,float Margin=0)
    {
        FString Path=FPaths::ProjectPluginsDir()/TEXT("RillLogin/Resources")/(FString(Name)+TEXT(".png"));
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
    static TSharedRef<SWidget> Window(TSharedRef<SWidget> Contents,FMargin Padding)
    {
        static FSlateBrush Edge=Art(TEXT("corner"),32,32,.24f);
        return SNew(SBorder).BorderImage(Paper()).Padding(0)
            [SNew(SBorder).BorderImage(&Edge).Padding(Padding)[Contents]];
    }
    static const FButtonStyle* Controls(bool Row=false)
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
        return Row?&Lines:&Buttons;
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
            else Pending.Add(Materials->IsChecked()?TEXT("1"):TEXT("0"));
        }
        return FReply::Handled();
    }
    static TSharedRef<SWidget> Label(FString Text,int32 Size,FLinearColor Color,bool Bold=false)
    {
        return SNew(STextBlock).Text(FText::FromString(Text)).ColorAndOpacity(Color).ShadowOffset(FVector2D(1,1)).ShadowColorAndOpacity(FLinearColor::Black)
        .Font(FCoreStyle::GetDefaultFontStyle(Bold?TEXT("Bold"):TEXT("Regular"),Size)).AutoWrapText(true);
    }
    static TSharedRef<SWidget> Button(FString Text,FString Action,bool Primary=false)
    {
        return SNew(SButton).ButtonStyle(Controls()).HAlign(HAlign_Center)
        .ContentPadding(FMargin(14,5)).OnClicked_Lambda([Action](){return Submit(Action);})
        [Label(Text,12,Primary?FLinearColor::White:Pale,true)];
    }
    static void Clear()
    {
        if (Root && GEngine && GEngine->GameViewport)
            GEngine->GameViewport->RemoveViewportWidgetContent(Root.ToSharedRef());
        Root.Reset(); User.Reset(); Pass.Reset(); Materials.Reset(); Pending.Empty();
    }
}
class FRillLoginModule : public IModuleInterface
{
public:
    void ShutdownModule() override { RillUI::Clear(); RillUI::Hud.Reset(); }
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
            Add(Label(TEXT("Male Hume   /   Warrior\nUse 3-14 letters, starting with one capital."),11,Pale));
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

void URillLogin::Vitals(const FString& Name, const TArray<int32>& Values)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View) return;
    if (Hud) View->RemoveViewportWidgetContent(Hud.ToSharedRef());
    Hud.Reset();
    if (Values.Num()!=8) return;
    auto Bars=SNew(SVerticalBox);
    Bars->AddSlot().AutoHeight().Padding(0,0,0,7)[Label(Name,12,Gold,true)];
    const FLinearColor Colors[]={FLinearColor(.21f,.85f,.49f),FLinearColor(.24f,.62f,1.f),
                                 FLinearColor(.99f,.69f,.21f),FLinearColor(.67f,.46f,1.f)};
    const TCHAR* Tags[]={TEXT("HP"),TEXT("MP"),TEXT("TP"),TEXT("XP")};
    for (int32 i=0;i<4;++i)
    {
        int32 Value=Values[2*i], Limit=Values[2*i+1];
        float Amount=Limit>0?FMath::Clamp(float(Value)/Limit,0.f,1.f):0.f;
        Bars->AddSlot().AutoHeight().Padding(0,1)
        [SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(29)[Label(Tags[i],10,Colors[i],true)]]
            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
            [SNew(SBox).HeightOverride(7)[SNew(SProgressBar).Style(Gauge()).Percent(Amount).FillColorAndOpacity(Colors[i])]]
            +SHorizontalBox::Slot().AutoWidth().Padding(10,0,0,0)
            [SNew(SBox).WidthOverride(99).HAlign(HAlign_Right)[Label(FString::Printf(TEXT("%d / %d"),Value,Limit),10,Pale)]]];
    }
    Bars->AddSlot().AutoHeight().Padding(0,7,0,0)[Label(TEXT("M   Menu      I   Items      K   Gear      P   Status"),9,Pale)];
    Hud=SNew(SBox).Visibility(EVisibility::HitTestInvisible).HAlign(HAlign_Right).VAlign(VAlign_Bottom)
        .Padding(FMargin(22))[SNew(SBox).WidthOverride(340)
        [Window(Bars,FMargin(14,10))]];
    View->AddViewportWidgetContent(Hud.ToSharedRef(),200);
}

void URillLogin::CharacterPanel(const FString& Title, const FString& Heading, const TArray<FString>& Rows,
                                int32 Selected, const TArray<FString>& Info, const FString& Footer, const FString& Action)
{
    using namespace RillUI;
    UGameViewportClient* View=GEngine->GameViewport;
    if (!View || !View->GetWorld()) return;
    auto* PC=View->GetWorld()->GetFirstPlayerController();
    if (!PC) return;
    Clear();
    auto Body=SNew(SVerticalBox);
    Body->AddSlot().AutoHeight()[Label(Title,17,Gold,true)];
    auto Tabs=SNew(SHorizontalBox);
    for (FString Tab : {FString(TEXT("Status")),FString(TEXT("Inventory")),FString(TEXT("Equipment")),FString(TEXT("Close"))})
        Tabs->AddSlot().FillWidth(1.f).Padding(0,0,5,0)[Button(Tab,Tab,Heading.StartsWith(Tab))];
    Body->AddSlot().AutoHeight().Padding(0,13)[Tabs];
    Body->AddSlot().AutoHeight().Padding(0,0,0,10)[Label(Heading,12,Pale,true)];
    auto List=SNew(SVerticalBox);
    for (int32 i=0;i<Rows.Num();++i)
    {
        const bool Active=i==Selected;
        static FSlateBrush Hand=Art(TEXT("yubi"),26,26);
        List->AddSlot().AutoHeight()
        [SNew(SButton).ButtonStyle(Controls(true)).ContentPadding(FMargin(1,1)).OnClicked_Lambda([i](){return Submit(FString::FromInt(i));})
            [SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth()[SNew(SImage).Image(&Hand).Visibility(Active?EVisibility::HitTestInvisible:EVisibility::Hidden)]
            +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Label(Rows[i],12,Active?FLinearColor::White:Pale,Active)]]];
    }
    auto Detail=SNew(SVerticalBox);
    for (int32 i=0;i<Info.Num();++i)
        Detail->AddSlot().AutoHeight().Padding(0,0,0,9)[Label(Info[i],i==0?14:11,i==0?Gold:Pale,i==0)];
    if (!Action.IsEmpty())
        Detail->AddSlot().AutoHeight().Padding(0,7)[Button(Action,TEXT("Apply"),true)];
    Body->AddSlot().AutoHeight()
    [SNew(SHorizontalBox)
        +SHorizontalBox::Slot().FillWidth(1.1f)[List]
        +SHorizontalBox::Slot().FillWidth(1.f).Padding(18,3,0,0)[Detail]];
    Body->AddSlot().AutoHeight().Padding(0,13,0,8)
    [SNew(SHorizontalBox)
        +SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Previous"),TEXT("Prev"))]
        +SHorizontalBox::Slot().AutoWidth().Padding(5,0)[Button(TEXT("Next"),TEXT("Next"))]
        +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8,0)[Label(Footer,10,Gold)]];
    Body->AddSlot().AutoHeight()[Label(TEXT("Arrows   Browse     Enter   Select     Q   Back     M   Close"),10,Pale)];
    Root=SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(FMargin(32,8))
        [SNew(SBox).WidthOverride(700)[Window(Body,FMargin(18,15))]];
    View->AddViewportWidgetContent(Root.ToSharedRef(),5000);
    FInputModeGameAndUI Mode;
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    Mode.SetHideCursorDuringCapture(false);
    PC->SetInputMode(Mode);
    PC->bShowMouseCursor=true;
}

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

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
    struct FMessage
    {
        TSharedPtr<SWidget> Frame;
        TSharedPtr<STextBlock> Line;
        double Expiry=0;
        FString Last;
    };
    static FMessage Messages[3];
    auto& Entry=Messages[Channel];
    if (!Entry.Frame)
    {
        auto Line=SAssignNew(Entry.Line,STextBlock)
            .Font(FCoreStyle::GetDefaultFontStyle("Regular",12))
            .ColorAndOpacity(FLinearColor::White).AutoWrapText(true)
            .ShadowOffset(FVector2D(1,1)).ShadowColorAndOpacity(FLinearColor::Black);
        Entry.Frame=SNew(SBox).HAlign(Channel==0?HAlign_Left:HAlign_Right)
            .VAlign(Channel==0?VAlign_Bottom:VAlign_Top)
            .Padding(FMargin(22,Channel==2?96:22,22,22))
            .Visibility_Lambda([Channel](){return FPlatformTime::Seconds()<Messages[Channel].Expiry?
                EVisibility::HitTestInvisible:EVisibility::Collapsed;})
            [SNew(SBox).WidthOverride(Channel==0?620:360)[Window(Line,FMargin(14,10))]];
        View->AddViewportWidgetContent(Entry.Frame.ToSharedRef(),190);
    }
    Entry.Expiry=Text.IsEmpty()?0:FPlatformTime::Seconds()+.25;
    if (Text!=Entry.Last)
    {
        Entry.Line->SetText(FText::FromString(Text));
        Entry.Last=Text;
    }
}
