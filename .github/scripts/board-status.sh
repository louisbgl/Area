#!/usr/bin/env bash
# Moves an issue's card on the project board to a Status column, forward only.
# "Forward" follows the order of the Status options on the board (Backlog first, Done last),
# so a late or replayed event never pulls a card back.
#
# Usage: board-status.sh <issue-number> <status-name>
# Env:   GH_TOKEN        token with the project scope
#        REPO            owner/name of the repository holding the issue
#        PROJECT_NUMBER  number of the project, owned by the repository owner (a user)
set -euo pipefail

issue="$1"
target="$2"
owner="${REPO%/*}"
name="${REPO#*/}"

project=$(gh api graphql -f owner="$owner" -F number="$PROJECT_NUMBER" -f query='
  query($owner: String!, $number: Int!) {
    user(login: $owner) {
      projectV2(number: $number) {
        id
        field(name: "Status") {
          ... on ProjectV2SingleSelectField { id options { id name } }
        }
      }
    }
  }' --jq '.data.user.projectV2')

project_id=$(jq -r '.id' <<<"$project")
field_id=$(jq -r '.field.id' <<<"$project")
option_id=$(jq -r --arg s "$target" '.field.options[] | select(.name == $s) | .id' <<<"$project")
if [ -z "$option_id" ]; then
  echo "::error::No \"$target\" column on the board"
  exit 1
fi

# A number that is a pull request, or doesn't exist, is not an error: `Closes #N` may point anywhere.
if ! items=$(gh api graphql -f owner="$owner" -f name="$name" -F number="$issue" -f query='
  query($owner: String!, $name: String!, $number: Int!) {
    repository(owner: $owner, name: $name) {
      issue(number: $number) {
        projectItems(first: 20) {
          nodes {
            id
            project { id }
            status: fieldValueByName(name: "Status") {
              ... on ProjectV2ItemFieldSingleSelectValue { name }
            }
          }
        }
      }
    }
  }' --jq '.data.repository.issue.projectItems.nodes' 2>/dev/null); then
  echo "::warning::#$issue is not an issue, skipped"
  exit 0
fi

item=$(jq -c --arg p "$project_id" '.[] | select(.project.id == $p)' <<<"$items")
if [ -z "$item" ]; then
  echo "::warning::#$issue is not on the board, skipped"
  exit 0
fi

item_id=$(jq -r '.id' <<<"$item")
current=$(jq -r '.status.name // ""' <<<"$item")
current_rank=$(jq --arg s "$current" '.field.options | map(.name) | index($s) // -1' <<<"$project")
target_rank=$(jq --arg s "$target" '.field.options | map(.name) | index($s)' <<<"$project")

if [ "$current_rank" -ge "$target_rank" ]; then
  echo "#$issue already in \"$current\", not moved to \"$target\""
  exit 0
fi

gh api graphql -f project="$project_id" -f item="$item_id" -f field="$field_id" -f option="$option_id" -f query='
  mutation($project: ID!, $item: ID!, $field: ID!, $option: String!) {
    updateProjectV2ItemFieldValue(input: {
      projectId: $project, itemId: $item, fieldId: $field,
      value: { singleSelectOptionId: $option }
    }) { projectV2Item { id } }
  }' >/dev/null

echo "::notice::#$issue moved from \"${current:-no status}\" to \"$target\""
