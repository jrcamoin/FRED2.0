# FRED development and deployment

Use `fred-alp-code` as the baseline for changes intended for the physical robot. Use `git worktree list` to locate the robot checkout and verify the branch and working tree before editing. Use a feature branch from this baseline when appropriate.

Follow this order for robot updates:

1. Edit and test the code locally.
2. Commit and push the changes to GitHub.
3. Open the team’s HumanFrame Studio through Tailscale. Upload the intended revision and test it in the simulator.
4. After the simulator passes, use the FRED robot deployment target to upload the same tested revision to the physical robot. Verify which revision is deployed and check the changed behavior on the robot.

Keep the simulator and robot deployment targets distinct. If the studio or robot is unavailable, record the exact step that is blocked and the commit that was tested.
