#pragma once
#include "CoreMinimal.h"
#include "ProceduralMeshComponent.h"
#include "RillLandscapeMesh.generated.h"

// UE 5.9 derives the physics cache key from the body setup and the provider ID.
// The base procedural mesh provider leaves that ID empty for all landscapes.
UCLASS(Transient)
class URillLandscapeMesh : public UProceduralMeshComponent
{
    GENERATED_BODY()
public:
    FString GeometryId;
    virtual void GetMeshId(FString& OutMeshId) override { OutMeshId = GeometryId; }
};
