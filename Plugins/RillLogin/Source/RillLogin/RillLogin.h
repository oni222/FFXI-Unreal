#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RillLogin.generated.h"

UCLASS()
class RILLLOGIN_API URillLogin : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Rill")
    static int32 LoadLandscape(APawn* Pawn, int32 Zone);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Present(int32 Page, const FString& Message, const TArray<FString>& Names);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static TArray<FString> Consume();
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Dismiss();
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void SayInput(const FString& Initial, const FString& Prompt);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void PlayerView(APawn* Pawn, const FString& Name);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Outfit(USkeletalMeshComponent* Driver, const TArray<USkeletalMesh*>& Pieces);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void CharacterPanel(const FString& Title, const FString& Heading, const TArray<FString>& Rows, int32 Selected, const TArray<FString>& Info, const FString& Footer, const FString& Action, const FString& Help, const TArray<int32>& Ids, const TArray<int32>& GearIds, const TArray<FString>& Slots, int32 Focus);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void MessageLine(int32 Channel, const FString& Text);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void FieldEffect(const FString& Clip,float Seconds,FVector Target,bool HasTarget);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Navigate(int32 Zone,float Zoom,FVector2D Center,const TArray<FVector>& Points,const FString& Clock,float Yaw);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Vitals(const FString& Name, const TArray<int32>& Values, const TArray<FString>& Allies, const TArray<int32>& Health);
};
