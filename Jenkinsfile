pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        PATH = "/usr/local/bin:/opt/homebrew/bin:${env.PATH}"
        IMAGE_NAME = 'iot-dashboard'
        CONTAINER_NAME = 'iot-dashboard'
        MQTT_HOST = '192.168.232.253'
        APP_URL = 'http://127.0.0.1:5002'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Syntax') {
            steps {
                sh '''
                    docker run --rm -v "$WORKSPACE:/app:ro" -w /app python:3.12-slim \
                      sh -c 'PYTHONPYCACHEPREFIX=/tmp/pycache python -m py_compile app.py sensors.py test_sensors.py test_app.py'
                '''
            }
        }

        stage('Test') {
            steps {
                sh '''
                    docker run --rm -v "$WORKSPACE:/app:ro" -w /app python:3.12-slim \
                      sh -c '
                        pip install --no-cache-dir -q pytest -r requirements.txt &&
                        PYTHONPYCACHEPREFIX=/tmp/pycache python -m pytest -v -p no:cacheprovider test_sensors.py test_app.py
                      '
                '''
            }
        }

        stage('Build') {
            steps {
                sh 'docker build -t $IMAGE_NAME:$BUILD_NUMBER .'
            }
        }

        stage('Deploy') {
            steps {
                sh '''
                    docker rm -f $CONTAINER_NAME || true
                    docker run -d \
                      --name $CONTAINER_NAME \
                      --restart unless-stopped \
                      -e MQTT_HOST=$MQTT_HOST \
                      -p 127.0.0.1:5002:5000 \
                      $IMAGE_NAME:$BUILD_NUMBER
                '''
            }
        }

        stage('Verify') {
            steps {
                sh '''
                    curl --fail --retry 10 --retry-delay 2 --retry-all-errors \
                      --connect-timeout 5 --max-time 10 $APP_URL/
                    curl --fail --silent --show-error $APP_URL/api/sensors
                '''
            }
        }
    }

    post {
        success {
            echo "Dashboard deployed: ${env.APP_URL}"
        }
        failure {
            sh '''
                docker ps -a --filter name=$CONTAINER_NAME
                docker logs --tail 50 $CONTAINER_NAME || true
            '''
        }
    }
}
