"""Run every query in athena/queries/*.sql through the Athena workgroup and
save each result set as a CSV under build/athena_results/.

Usage:
    python scripts/run_athena_queries.py --stack youtube_etl
"""

import argparse
import csv
import glob
import io
import os
import time

import boto3

QUERY_WAIT = 10
MAX_WAIT = 60 * 15


def wait_for_query(athena, execution_id):
    for _ in range(MAX_WAIT // QUERY_WAIT):
        state = athena.get_query_execution(QueryExecutionId=execution_id)[
            "QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            return state
        time.sleep(QUERY_WAIT)
    return "TIMEOUT"


def fetch_results(athena, execution_id):
    page = athena.get_query_results(QueryExecutionId=execution_id)
    rows = page["ResultSet"]["Rows"]
    header = [c.get("VarCharValue", "") for c in rows[0]["Data"]]
    out = [header]
    for row in rows[1:]:
        out.append([c.get("VarCharValue", "") for c in row.get("Data", [])])
    # note: get_query_results returns the first page (up to 1000 rows)
    return out


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser()
    parser.add_argument("--stack", default="youtube_etl",
                        help="CloudFormation stack name")
    args = parser.parse_args()

    cf = boto3.client("cloudformation")
    outputs = {
        o["OutputKey"]: o["OutputValue"]
        for o in cf.describe_stacks(StackName=args.stack)["Stacks"][0]["Outputs"]
    }
    database = outputs["DatabaseName"]
    workgroup = outputs["AthenaWorkGroupName"]

    athena = boto3.client("athena")
    out_dir = os.path.join(here, "..", "build", "athena_results")
    os.makedirs(out_dir, exist_ok=True)

    for path in sorted(glob.glob(os.path.join(here, "..", "athena", "queries", "*.sql"))):
        sql = open(path).read()
        name = os.path.splitext(os.path.basename(path))[0]
        print(f"running {name} ...")
        resp = athena.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": database},
            WorkGroup=workgroup,
        )
        state = wait_for_query(athena, resp["QueryExecutionId"])
        if state != "SUCCEEDED":
            print(f"  FAILED ({state}): {name}")
            continue
        results = fetch_results(athena, resp["QueryExecutionId"])
        csv_path = os.path.join(out_dir, f"{name}.csv")
        with open(csv_path, "w", newline="") as fh:
            csv.writer(fh).writerows(results)
        print(f"  ok -> {csv_path} ({len(results) - 1} rows)")


if __name__ == "__main__":
    main()
