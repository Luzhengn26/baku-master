#!groovy
@Library('utils') import de.tech26.Utils
jutils = new Utils(steps, env, scm, currentBuild)

def LiveDeployEnabled = true

def manualEnvironments = ['live', 'all']
// Keep environments ordered in order of deployment priority
def allEnvironments = ['live']

properties(
    [
        parameters([
                string(name: 'DEPLOYMENT_DIRECTORY', defaultValue: '',
                    description: 'Specify deployment directory for pipelines to be updated\n(e.g. pipelines/n26-audit-logs,pipelines/n26-google-sheets)', trim: true),
                choice(name: 'ENVIRONMENT', choices: manualEnvironments, description: 'Select environment for deployment'),
                choice(name: 'DEPLOY_JOBS', choices: ['Yes', 'No'], description: 'Do you want to deploy generated CronJobs in selected environment?')
        ])
    ]
)

node {
    try {
        // we substitute jutils.configureBuild() with `Setup` step due to user input parameters being overwritten by it
        stage('Setup') {
            jutils.sendDatadogMetricUpdate(project.name, null, "none", "none", "count",
                jutils.createSuccessBuildMetricName("jobStart"), 1
            )
            jutils.cleanWorkspace()
            jutils.checkoutRepo()
        }
        deleteDir()
        checkout scm

        def changedFiles = changedFilesInMaster()
        def changedPipelineFiles = changedFiles.split("\n").findAll{ it.startsWith("pipelines") }

        def bakuCoreChangeDetected = changedFiles.contains("src/baku/") || changedFiles.contains("configs/")
        def dbMigrationIncluded = changedFiles.contains("db/migration/")
        def bakuApiAutomationChangeDetected = changedFiles.contains("src/api/") || changedFiles.contains("src/automation/")
        // regex is tricky in Jenkins: https://stackoverflow.com/questions/40454558/jenkins-pipeline-java-io-notserializableexception-java-util-regex-matcher-error

        // check how the build is triggered and select environment(s)
        def isTriggeredByCommit = currentBuild.getBuildCauses('com.cloudbees.jenkins.GitHubPushCause').size()
        def isTriggeredByUser = currentBuild.getBuildCauses('hudson.model.Cause$UserIdCause').size()
        def deploymentEnvironments = []
        if (isTriggeredByUser) {
            if (params.ENVIRONMENT == "all") {
                deploymentEnvironments = allEnvironments // use all environments
            } else {
                deploymentEnvironments = [ params.ENVIRONMENT ] // use selected environment
            }
            echo "Manual deployment will be done in ${deploymentEnvironments}"
        } else {
            // select all environments for usual CD process: dev -> staging -> live
            deploymentEnvironments = allEnvironments
        }

        stage("Docker: Build") {
            withCredentials([string(credentialsId: "jenkins-artifactory-pip-url", variable: "N26_PIP_INDEX_URL")]) {
              sh "./docker_build.sh"
            }
        }

        if (env.BRANCH_NAME == "master") {

            lock("${env.JOB_NAME}") {

                stage("Docker: Push") {
                    sh "./docker_push.sh"
                }

                stage("Generate: Changelog") {
                    // create changelog
                    writeFile file: "src/changes.txt", text: changedPipelineFiles.join(",")
                }

                stage("Generate: Helm Charts") {
                    echo "Listing static helm files:"
                    sh "find helm/ -type f | grep yaml | grep -v -e 'template.yaml'"

                    if (params.DEPLOYMENT_DIRECTORY != "") {
                        echo "Generating Helm Charts for: ${params.DEPLOYMENT_DIRECTORY}"
                        sh "python3 -m helm.generator --path=${params.DEPLOYMENT_DIRECTORY}"
                    } else if (changedFiles.contains("pipelines/")) {
                        echo "Generating Helm Charts for: ${changedPipelineFiles}"
                        sh "python3 -m helm.generator --changelog=src/changes.txt"
                    } else {
                        echo "No pipelines to deploy."
                    }

                    echo "Listing all helm files:"
                    sh "find helm/ -type f | grep yaml | grep -v -e 'template.yaml'"
                }

                // Perform deployemnt for all or user selected environment
                deploymentEnvironments.each {
                    environment ->

                    if (environment == 'live' && !LiveDeployEnabled) {
                        echo "skipping live deployment due to LiveDeployEnabled freeze"
                    } else {
                        // Deployment
                        def clusterName = "backend-${environment}-fra"
                        echo "Running ${environment} deployment in ${clusterName}"

                        // Step 1: Migration
                        // TODO enable after Baku migrated to a provisioned instance in Live
                        if (environment != 'live') {
                            if (dbMigrationIncluded) {
                                stage("${environment}: Migrate DB") {
                                    jutils.runDatabaseMigration(clusterName, project.name)
                                }
                            } else {
                                echo "Skipping ${environment} db migration as no changes were detected."
                            }
                        }

                        // Step 2: Baku Pipelines
                        stage("${environment}: Deploy Pipelines") {
                            // changed jobs are always deployed for live environment
                            if (params.DEPLOY_JOBS == 'Yes') {
                                k8sDeployAll(jutils, environment, 'fra', [])
                            } else {
                                echo "Skipping deployment of ${environment} pipelines."
                            }
                        }
                    }
                } // end each deploymentEnvironments
            } // end lock env.JOB_NAME
        } else {
            echo "Branch ${env.BRANCH_NAME} is not deployable."
        }
        currentBuild.result = "SUCCESS"

    } catch (err) {

        echo "ERROR: ${err}"

        if (currentBuild.result == null) {
            currentBuild.result = "FAILURE"
        }

    } finally {
        jutils.sendNotification()
    }
}

def k8sDeployAll(jutils, environment, region, excludes=[]) {
    def Set<String> tmp = []
    def Set<String> files = []
    tmp.addAll(findFiles(glob: "helm/${region}/${environment}/**/*.yaml").collect{ "${it.path}" })
    tmp.each {
        file ->
        if (!excludes.find{it == file}) {
            files.add(file)
        }
    }

    // partition the list of all pipelines in chunks of 10 so that jenkins don't complain/crash
    files.collate(10).each {
        file_chunk ->
        def deployTasks = [:]
        file_chunk.each {
            file ->
            def file_name = file.split("/").last()
            def task_name = file_name.split("\\.").first()
            def file_content = readFile(file)
            def has_schedule = file_content.contains("schedule:")

            if (has_schedule) {
                deployTasks[task_name] = { ->
                    stage(task_name) {
                        try {
                            jutils.runJob("backend-${environment}-${region}", "baku-${task_name}", "", [valuesFile: file.replace("helm/", ""), timeout: 300, historyMax: 1])
                        } catch(error) {
                            echo "Retrying ${task_name}"
                            retry(2) {
                                sleep(15)
                                jutils.runJob("backend-${environment}-${region}", "baku-${task_name}", "", [valuesFile: file.replace("helm/", ""), timeout: 300, historyMax: 1])
                            }
                        }
                    }
                }
            } else {
                deployTasks[task_name] = { ->
                    stage(task_name) {
                        jutils.deployMicroservice("backend-${environment}-${region}", "baku-${task_name}", "", [valuesFile: file.replace("helm/", ""), timeout: 300, historyMax: 3])
                    }
                }
            }
        }

        parallel deployTasks
    }
}

def changedFilesInMaster() {
    echo "changedFilesInMaster()"
    def changedFiles = steps.sh(script: "git --no-pager diff --diff-filter=d --name-only HEAD~1..HEAD", returnStdout: true)
    echo "changedFiles = ${changedFiles}"
    return changedFiles
}
