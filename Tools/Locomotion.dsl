(animgraph `AnimGraph`
  (bind Idle (`SequencePlayer` :`Sequence` "/Game/HumePolished/Actions/A_Idle_idl0.A_Idle_idl0" :`bLoopAnimation` true))
  (bind Walk (`SequencePlayer` :`Sequence` "/Game/Player/A_Walk.A_Walk" :`bLoopAnimation` true :`Method` "SyncGroup" :`GroupName` "FootCycle"))
  (bind Run (`SequencePlayer` :`Sequence` "/Game/Player/A_Run.A_Run" :`bLoopAnimation` true :`Method` "SyncGroup" :`GroupName` "FootCycle"))
  (bind Gait (`TwoWayBlend` :`A` Walk :`B` Run :`AlphaInputType` "Bool" :`bAlphaBoolEnabled` (`self.IsSprinting`) :`AlphaBoolBlend` (struct :`BlendInTime` 0.22 :`BlendOutTime` 0.24 :`BlendOption` "HermiteCubic")))
  (bind Ground (`TwoWayBlend` :`A` Idle :`B` Gait :`AlphaInputType` "Bool" :`bAlphaBoolEnabled` (`self.IsStriding`) :`AlphaBoolBlend` (struct :`BlendInTime` 0.16 :`BlendOutTime` 0.22 :`BlendOption` "HermiteCubic")))
  (bind Jump (`SequencePlayer` :`Sequence` "/Game/Player/A_Jump.A_Jump" :`bLoopAnimation` false))
  (bind Air (`TwoWayBlend` :`A` Ground :`B` Jump :`AlphaInputType` "Bool" :`bAlphaBoolEnabled` (`self.IsAirborne`) :`AlphaBoolBlend` (struct :`BlendInTime` 0.1 :`BlendOutTime` 0.17 :`BlendOption` "HermiteCubic") :`bResetChildOnActivation` true))
  (bind Root_0 (`Root` :`Result` Air)))
