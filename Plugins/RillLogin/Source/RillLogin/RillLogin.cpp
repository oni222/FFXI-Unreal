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


namespace RillUI
{
    static TSharedPtr<SWidget> Root;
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
    void ShutdownModule() override { RillUI::Clear(); }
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
