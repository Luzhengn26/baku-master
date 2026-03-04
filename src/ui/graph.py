# Third Party Dependencies
from graphviz import Digraph


def validate_graph(pipeline_config):
    messages = []
    jobs = pipeline_config["jobs"]
    for name, job in jobs.items():
        for dep in job["depends_on"]:
            if dep not in jobs:
                messages.append(
                    {
                        "type": "Error",
                        "msg": f"Non-existing dependency <code>{dep}</code> specified by job <code>{name}</code>",
                    }
                )
    return messages


def render_svg(config):
    """Render the job dependency graph via Graphviz as SVG."""
    dot = Digraph(
        name=config["name"],
        node_attr={"shape": "box", "color": "gray77", "fontname": "Arial", "fontsize": "10"},
        edge_attr={"color": "gray42"},
    )
    for job in config["jobs"]:
        dot.node(job, job, href=config["jobs"][job]["url"])
    for job in config["jobs"]:
        for dep in config["jobs"][job]["depends_on"]:
            if dep not in config["jobs"]:
                dot.node(dep, dep, color="red", style="dashed", fontcolor="gray77")
            dot.edge(dep, job)
    svg = dot.pipe(format="svg").decode("utf-8")
    return svg


def add_reverse_dependencies(pipeline_config):
    """Add inverse job dependencies to the graph."""
    jobs = pipeline_config["jobs"]
    for job in jobs.values():
        job["followed_by"] = []

    for name, job in jobs.items():
        for dep in job["depends_on"]:
            if dep in jobs:
                if name not in jobs[dep]["followed_by"]:
                    jobs[dep]["followed_by"].append(name)

    return pipeline_config


def get_parallel_jobs(pipeline_config, job_name):
    """Compute all jobs which may run in parallel to the specified one."""
    jobs = pipeline_config["jobs"]
    # Start with all possible jobs.
    result = [job for job in jobs if job != job_name]

    # Remove all previous and following jobs via breadth-first search.
    for key in ("depends_on", "followed_by"):
        nodes = set(jobs[job_name][key])
        while len(nodes) > 0:
            node = nodes.pop()
            if node in result:
                result.remove(node)
            nodes.update(set(jobs[node][key]))

    # The remaining jobs may run in parallel.
    return result
