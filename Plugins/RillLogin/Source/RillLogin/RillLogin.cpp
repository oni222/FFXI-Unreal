#include "RillLogin.h"
#include "Engine/Engine.h"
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
        return SNew(STextBlock).Text(FText::FromString(Text)).ColorAndOpacity(Color)
        .Font(FCoreStyle::GetDefaultFontStyle(Bold?TEXT("Bold"):TEXT("Regular"),Size)).AutoWrapText(true);
    }
    static TSharedRef<SWidget> Button(FString Text,FString Action,bool Primary=false)
    {
        return SNew(SButton).ButtonColorAndOpacity(Primary?FLinearColor(.09f,.44f,.49f):FLinearColor(.08f,.15f,.22f))
        .ContentPadding(FMargin(15,10)).OnClicked_Lambda([Action](){return Submit(Action);})
        [Label(Text,13,FLinearColor::White,true)];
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
        Add(SAssignNew(User,SEditableTextBox).Text(FText::FromString(Previous))
            .HintText(FText::FromString(Page==3?TEXT("Rowan"):TEXT("3-15 letters, digits or _")))
            .Font(FCoreStyle::GetDefaultFontStyle("Regular",14)).Padding(FMargin(10,8)),5);
        if (Page<2)
        {
            Add(Label(TEXT("Password"),11,Pale,true));
            Add(SAssignNew(Pass,SEditableTextBox).IsPassword(true).AllowContextMenu(false)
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
            [SNew(SBorder).BorderImage(White).BorderBackgroundColor(FLinearColor(.012f,.03f,.055f,.97f))
            .Padding(FMargin(30,25))[Panel]]];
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
            [SNew(SBox).HeightOverride(7)[SNew(SProgressBar).Percent(Amount).FillColorAndOpacity(Colors[i])]]
            +SHorizontalBox::Slot().AutoWidth().Padding(10,0,0,0)
            [SNew(SBox).WidthOverride(99).HAlign(HAlign_Right)[Label(FString::Printf(TEXT("%d / %d"),Value,Limit),10,Pale)]]];
    }
    Bars->AddSlot().AutoHeight().Padding(0,7,0,0)[Label(TEXT("M   Menu      I   Items      K   Gear      P   Status"),9,Pale)];
    Hud=SNew(SBox).Visibility(EVisibility::HitTestInvisible).HAlign(HAlign_Right).VAlign(VAlign_Bottom)
        .Padding(FMargin(22))[SNew(SBox).WidthOverride(340)
        [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
        .BorderBackgroundColor(FLinearColor(.008f,.025f,.052f,.91f)).Padding(FMargin(16,11))[Bars]]];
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
        List->AddSlot().AutoHeight().Padding(0,1)
        [SNew(SButton).ContentPadding(FMargin(10,6)).OnClicked_Lambda([i](){return Submit(FString::FromInt(i));})
            .ButtonColorAndOpacity(Active?FLinearColor(.08f,.49f,.55f):FLinearColor(.09f,.17f,.25f))
            [Label(Rows[i],11,Active?FLinearColor::White:Pale,Active)]];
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
        [SNew(SBox).WidthOverride(700)[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
        .BorderBackgroundColor(FLinearColor(.009f,.024f,.053f,.97f)).Padding(FMargin(23,19))[Body]]];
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
