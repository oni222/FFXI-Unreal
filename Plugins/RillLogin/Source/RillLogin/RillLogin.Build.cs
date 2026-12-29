using UnrealBuildTool;
public class RillLogin : ModuleRules
{
    public RillLogin(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage=PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","Slate","SlateCore","InputCore","ProceduralMeshComponent"});
    }
}
