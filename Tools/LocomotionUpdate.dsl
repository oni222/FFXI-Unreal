(event `self.BlueprintUpdateAnimation`
  (bind owner (`self.TryGetPawnOwner`))
  (if (`KismetSystemLibrary.IsValid` owner)
    (bind speed (`KismetMathLibrary.VSizeXY` (`Actor.GetVelocity` owner)))
    (set `self.IsStriding` (> speed 5.0))
    (set `self.IsSprinting` (> speed 225.0))
    (set `self.IsAirborne` (`NavMovementComponent.IsFalling` (`Pawn.GetMovementComponent` owner)))))
