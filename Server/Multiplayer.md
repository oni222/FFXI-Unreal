# Multiplayer checks

Run the host from Windows with the project’s UE 5.9 build, local AirSkyBoat installation, and the Python dependencies in `Saved/seat-test-deps` (AsyncSSH and cryptography). Close active play sessions first. The tests use temporary characters and the same seat directories as the launcher.

## Two local Unreal clients

Run `./Test-Multiplayer.ps1` in the project directory. The host builds a guest zip, extracts it into `Saved/GuestCheck`, and starts a separate Unreal process for each character. Look for “Verified both clients, inventory and gil.” The guest captures trade and Bazaar screenshots under `Saved/GuestCheck/Saved/Screenshots/WindowsEditor`.

## Six sessions

Run `./Test-Multiplayer.ps1 -Mode Group`. This checks server state with one local session and five SSH streams on loopback. It expects zero zone tax by default. For an existing nonzero server rate, set `RILL_EXPECT_TAX` to the configured basis points. This changes only the test assertion. Each disposable character starts with 1,000 gil. The buyer takes two of four crystals at 50 gil each and pays any tax rounded down to whole gil. The group also checks Cover before and after the Paladin joins the party.

## Two computers

On a trusted private network run `./Test-Multiplayer.ps1 -Mode LAN -LocalAddress HOST_IP -GuestAddress GUEST_IP` using the current IPv4 addresses. The host accepts one guest from that address on TCP 49873 for up to 15 minutes. The connection uses a temporary TLS certificate. The host checks the source address, so use only a network you control.

Once “Awaiting guest” appears, copy the freshly generated `Saved/RillGuest.zip` through a trusted private channel. Extract into a new directory on the guest. Each run uses a different certificate. Keep this package out of public repositories.

- Windows guests use `Test-Guest.cmd`. Set `UE59_ROOT` if Unreal is outside the default installation directory.
- Linux guests use `UE59_ROOT=/path/to/UE_5.9 bash Test-Guest.sh`. This requires Python 3 and a native UE 5.9 toolchain capable of building the plugin. Linux execution remains unverified.

The guest has no server account credentials. The host handles the two disposable characters and checks the final inventory and balances. The test closes both game windows automatically. Normal interactive play still uses the separately configured SSH launcher.
