# Git cheatsheet

- Undo the last commit but keep the changes: git reset --soft HEAD~1
- Save work without committing: git stash, then git stash pop
- Bring one commit from another branch: git cherry-pick <sha>
- Find the commit that broke something: git bisect start
- Recover a lost commit: git reflog
