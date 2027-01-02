#include "RillLogin.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "RillLandscapeMesh.h"
#include "Hash/Blake3.h"
#include <charconv>

// Read Noesis' triangulated, positive, unified v/vt/vn export. Build just the
// current zone. Group disconnected OBJ chunks using the same DAT texture.
namespace
{
struct FZoneSection
{
    TArray<int32> Indices;
    TArray<FVector> Positions;
    TArray<FVector2D> UVs;
    TArray<FVector> Normals;
};
// The alpha channel on these solid surfaces holds shading. Keep the
// cutout material for foliage, crests, smoke and sky layers in the same OBJ.
bool UsesShadingAlpha(int32 Zone, const FString& Key)
{
    // Ronfaure's stone/grass atlas also appears in the eastern forest,
    // past zones and the plateau. Its trailing spaces vary by export.
    if (Key.StartsWith(TEXT("model   ron_wf"))) return true;
    switch (Zone)
    {
    case 131: case 183: case 287:
        return Key.StartsWith(TEXT("model   kab"));
    case 133: case 189: case 274: case 275:
        return Key.StartsWith(TEXT("model   me3_g05"));
    case 223: case 224: case 225: case 226:
        return Key.StartsWith(TEXT("ship_f  ")) || Key.StartsWith(TEXT("model   em")) ||
               Key.StartsWith(TEXT("model   wi_tow"));
    case 278: case 299:
        return Key.StartsWith(TEXT("model   zva_")) || Key.StartsWith(TEXT("model   yuk2")) ||
               Key.StartsWith(TEXT("model   hitugi"));
    case 291: case 292:
        return Key.StartsWith(TEXT("model   fg")) || Key.StartsWith(TEXT("model   win0")) ||
               Key.StartsWith(TEXT("model   riv")) || Key.StartsWith(TEXT("model   hashi")) ||
               Key.StartsWith(TEXT("model   stone")) || Key.StartsWith(TEXT("model   step0"));
    case 293:
        return Key.StartsWith(TEXT("model   stone"));
    default:
        return false;
    }
}
template<class T> bool NextNumber(const char*& P,const char* End,T& Value)
{
    while(P<End && (*P==' ' || *P=='\t')) ++P;
    auto Result=std::from_chars(P,End,Value);
    P=Result.ptr;
    return Result.ec==std::errc{};
}
}
int32 URillLogin::LoadLandscape(APawn* Pawn,int32 Zone)
{
    if(!Pawn || Zone<1 || Zone>299) return 0;
    const FString Folder=FPaths::ProjectSavedDir()/TEXT("ZoneCache")/FString::FromInt(Zone);
    if(!FPaths::FileExists(Folder/TEXT("ready.json"))) return 0;
    auto* Master=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Player/M_ZoneLandscape.M_ZoneLandscape"));
    if(!Master) return 0;
    TArray<uint8> Raw;
    if(!FFileHelper::LoadFileToArray(Raw,*(Folder/TEXT("City.obj")))) return 0;
    const char* P=reinterpret_cast<const char*>(Raw.GetData());
    const char* End=P+Raw.Num();
    TArray<FVector> Vertices,Normals;
    TArray<FVector2D> Coordinates;
    TMap<FString,FZoneSection> Sections;
    FZoneSection* Part=nullptr;
    TMap<int32,int32> Local;
    int32 Triangles=0;
    while(P<End)
    {
        const char* E=static_cast<const char*>(memchr(P,'\n',End-P));
        if(!E) E=End;
        if(E-P>=3 && P[0]=='v')
        {
            char Kind=P[1];
            P+=2;
            float X,Y,Z;
            if(!NextNumber(P,E,X)||!NextNumber(P,E,Y)) return 0;
            if(Kind=='t') Coordinates.Emplace(X,1.f-Y);
            else
            {
                if(!NextNumber(P,E,Z)) return 0;
                if(Kind=='n') Normals.Emplace(X,Z,-Y);
                else Vertices.Emplace(X*100,Z*100,-Y*100);
            }
        }
        else if(E-P>7 && !memcmp(P,"usemtl ",7))
        {
            // Padding is part of the DAT texture name, even before .png.
            FString Key=FString(int32(E-P-7),P+7);
            Key.RemoveFromEnd(TEXT("\r"));
            if(Key.Contains(TEXT("/"))||Key.Contains(TEXT("\\"))) return 0;
            // Noesis annotates some load-bearing stone sections with a
            // blend suffix. Retain the section and load the base DAT texture.
            if(Key.Contains(TEXT("_explicit")) && !FPaths::FileExists(Folder/(Key+TEXT(".png"))))
            {
                Key.RemoveFromEnd(TEXT("_explicitsoftblend"));
                Key.RemoveFromEnd(TEXT("_explicitnoblend"));
            }
            Part=Key.TrimStartAndEnd().IsEmpty()?nullptr:&Sections.FindOrAdd(Key);
            Local.Reset();
        }
        else if(Part && E-P>2 && P[0]=='f' && P[1]==' ')
        {
            ++P;
            int32 Face[3];
            for(int32& Id:Face)
            {
                if(!NextNumber(P,E,Id) || Id<1 || Id>Vertices.Num() || Id>Coordinates.Num()) return 0;
                while(P<E && *P!=' ' && *P!='\t') ++P;
                --Id;
            }
            // Triangle strip connectors can repeat a position with a different
            // UV index. Chaos cooks single precision even in large worlds.
            const FVector3f A(Vertices[Face[0]]), B(Vertices[Face[1]]), C(Vertices[Face[2]]);
            if(A==B || B==C || A==C || FVector3f::CrossProduct(B-A,C-A).SizeSquared()==0.f)
            {
                if(E==End) break;
                P=E+1;
                continue;
            }
            for(const int32 Id:Face)
            {
                if(int32* Index=Local.Find(Id)) Part->Indices.Add(*Index);
                else
                {
                    const int32 N=Part->Positions.Add(Vertices[Id]);
                    Local.Add(Id,N);
                    Part->Indices.Add(N);
                    Part->UVs.Add(Coordinates[Id]);
                    Part->Normals.Add(Normals.IsValidIndex(Id)?Normals[Id]:FVector::UpVector);
                }
            }
            ++Triangles;
        }
        if(E==End) break;
        P=E+1;
    }
    if(!Triangles) return 0;
    const FString GeometryId=TEXT("RillLandscape_v3_")+LexToString(FBlake3::HashBuffer(Raw.GetData(),Raw.Num()));
    Raw.Empty(); Vertices.Empty(); Coordinates.Empty(); Normals.Empty(); Local.Empty();
    UWorld* World=Pawn->GetWorld();
    auto* Owner=World->SpawnActor<AActor>();
    if(!Owner) return 0;
    const FName Name(*FString::Printf(TEXT("RillZone_%d"),Zone));
    auto* Mesh=NewObject<URillLandscapeMesh>(Owner,Name,RF_Transient);
    Mesh->GeometryId=GeometryId;
    Owner->SetRootComponent(Mesh);
    Mesh->bUseComplexAsSimpleCollision=true;
    Mesh->SetCollisionProfileName(TEXT("BlockAll"));
    Mesh->bUseAsyncCooking=false;
    int32 Index=0,Textured=0;
    for(auto& Entry:Sections)
    {
        auto& Data=Entry.Value;
        if(Data.Indices.IsEmpty()) continue;
        auto* Material=UMaterialInstanceDynamic::Create(Master,Mesh);
        if(auto* Texture=FImageUtils::ImportFileAsTexture2D(Folder/(Entry.Key+TEXT(".png"))))
        {
            Material->SetTextureParameterValue(TEXT("Diffuse"),Texture);
            // The dungeon stone textures store shading in alpha.
            const bool GardenStone=Zone==35 && Entry.Key.StartsWith(TEXT("model   ")) &&
                (Entry.Key.Contains(TEXT("kabe")) || Entry.Key.Contains(TEXT("sin")) ||
                 Entry.Key.Contains(TEXT("piller")));
            // Nyzul circle tiles use the alpha channel on a single layer
            // of stone. Masking that layer exposes the void below the room.
            const bool NyzulFloor=Zone==77 && Entry.Key==TEXT("model   ar_circl");
            if(GardenStone || NyzulFloor || UsesShadingAlpha(Zone,Entry.Key) ||
               ((Zone==42 || Zone==26) && Entry.Key.StartsWith(TEXT("model   "))) ||
               Entry.Key.Contains(TEXT("ron_jim")) || Entry.Key.Contains(TEXT("ron_kab")) ||
               Entry.Key.Contains(TEXT("ron_ro")))
                Material->SetScalarParameterValue(TEXT("Opaque"),1.f);
            ++Textured;
        }
        Mesh->CreateMeshSection_LinearColor(Index,Data.Positions,Data.Indices,Data.Normals,Data.UVs,
            TArray<FLinearColor>(),TArray<FProcMeshTangent>(),false);
        Mesh->SetMaterial(Index++,Material);
        Data=FZoneSection();
    }
    if(!Index){ Owner->Destroy(); return 0; }
    // Cook once after all material sections have been populated.
    for(int32 I=0;I<Index;++I) Mesh->GetProcMeshSection(I)->bEnableCollision=true;
    FProcMeshSection Last=*Mesh->GetProcMeshSection(Index-1);
    Mesh->SetProcMeshSection(Index-1,Last);
    Mesh->RegisterComponent();
    for(TActorIterator<AStaticMeshActor> It(World);It;++It)
    {
        UStaticMesh* Asset=It->GetStaticMeshComponent()->GetStaticMesh();
        if(Asset && Asset->GetPathName().StartsWith(TEXT("/Game/Sandy/")))
        {
            It->SetActorHiddenInGame(true);
            It->SetActorEnableCollision(false);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("RillLandscape zone=%d triangles=%d textures=%d/%d"),Zone,Triangles,Textured,Index);
    return Triangles;
}
