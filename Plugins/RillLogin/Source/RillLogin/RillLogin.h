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
    static void Present(int32 Page, const FString& Message, const TArray<FString>& Names);
    UFUNCTION(BlueprintCallable, Category="Rill")
    static TArray<FString> Consume();
    UFUNCTION(BlueprintCallable, Category="Rill")
    static void Dismiss();
};
 // Runtime viewport interface.
