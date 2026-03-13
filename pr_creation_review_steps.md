# Steps for Pull Request Creation and Review

## Step 1: Commit Artifacts
- Add the generated artifacts to the Git repository.
  - Files to include:
    1. `contracts/invoice_collection_risk_14d.yaml`
    2. `metrics/invoice_collection_risk_14d.sql`
- Commit message example:
  ```
  feat: add invoice_collection_risk_14d data product
  ```

## Step 2: Open a Pull Request
- Create a new pull request (PR) from the feature branch to the main branch.
- PR title example:
  ```
  feat: add invoice_collection_risk_14d data product
  ```
- PR description:
  - Include a summary of the changes.
  - Highlight the purpose of the data product.
  - Mention any specific areas that need review (e.g., SQL logic, contract schema).

## Step 3: Automated Code Review
- Trigger automated checks using Claude Code Review or similar tools.
- Checks to perform:
  1. **SQL Correctness**: Validate the SQL query syntax and logic.
  2. **Contract Schema Validation**: Ensure the YAML contract adheres to the required schema.
  3. **Policy Compliance**: Verify that the policy aligns with organizational standards (e.g., `internal_only`).
  4. **Security Risks**: Identify potential vulnerabilities (e.g., sensitive data exposure).
  5. **Breaking Changes**: Check for compatibility with existing systems.

## Step 4: Address Review Comments
- Review comments example:
  - ⚠ Query may expose customer identifiers. Recommendation: remove `customer_id` column or apply masking.
- Update the PR to address any issues raised during the review.
- Push changes to the feature branch to update the PR.

## Step 5: Human Approval
- Assign the PR to the relevant data steward or team (e.g., Finance Ops).
- Reviewer actions:
  - Verify the metric definition.
  - Ensure compliance with organizational standards.
- Approve the PR if all checks pass.

## Step 6: Merge the PR
- Once approved, merge the PR into the main branch.
- Ensure the CI/CD pipeline is triggered for deployment.